#!/usr/bin/env python3
"""把 HAR 里的登录态脱敏，再交给 har-to-openapi。

仓库里没有另一支 sanitize_evidence.py。日志脱敏在 common.utils，标记是 ***。
本脚本沿用同一组键名和同一个标记，不另起一套。

清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，
以及 Cookie 的值（登录态）。保留请求方法、业务路径、非敏感字段名和响应形状。

未脱敏文件不会被原样写出。输出必须仍是 .har，.gitignore 会拦住 *.har。
不要把 HAR 提交进仓库。

先脱敏，再转换。Node 需要 22.19 或更高。--include-domains 只写业务主机名。

    python tools/sanitize_har.py 原始.har -o 脱敏.har
    npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml

正式测试结论仍须当轮打真实接口。HAR 回放和生成的清单不能当成通过。
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.utils import MASK, is_sensitive_key, redact_data, redact_text

_JWT = re.compile(r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}")
_BEARER = re.compile(r"\b(?:bearer|basic)\s+[\w.~+/=-]{4,}", re.I)
_URL_USERINFO = re.compile(r"://[^\s/@]+:[^\s/@]+@")
_SENSITIVE_PAIR = re.compile(
    r"(?i)(?:authorization|cookie|password|passwd|pwd|secret|token|api[-_]?key|session)\s*=\s*(?!\*\*\*)\S"
)


class HarSanitizeError(ValueError):
    """脱敏不能完成。调用方不得把原始 HAR 当作输出。"""


def sanitize_url(url: str) -> str:
    """去掉 URL 里的账号口令，再按日志规则处理查询串里的敏感键。路径保留。"""
    try:
        parts = urlsplit(url)
    except ValueError:
        return redact_text(url)
    if parts.username or parts.password or (parts.netloc and "@" in parts.netloc):
        host = parts.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        netloc = f"{host}:{parts.port}" if parts.port else host
        url = urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    return redact_text(url)


def _sanitize_named_values(items: Any, *, cookies: bool) -> Any:
    if not isinstance(items, list):
        return _redact_plain(items)
    cleaned = []
    for item in items:
        if not isinstance(item, Mapping) or "name" not in item or "value" not in item:
            cleaned.append(_redact_plain(item))
            continue
        new = {key: _redact_plain(value) if key != "value" else value for key, value in item.items()}
        name = str(item.get("name", ""))
        if cookies or is_sensitive_key(name):
            new["value"] = MASK
        else:
            value = item.get("value")
            new["value"] = redact_text(value) if isinstance(value, str) else value
        cleaned.append(new)
    return cleaned


def _sanitize_headers(headers: Any) -> Any:
    return _sanitize_named_values(headers, cookies=False)


def _sanitize_cookies(cookies: Any) -> Any:
    return _sanitize_named_values(cookies, cookies=True)


def _body_text(text: str, mime: str | None) -> str:
    mime_text = (mime or "").lower()
    stripped = text.lstrip()
    looks_json = "json" in mime_text or stripped.startswith("{") or stripped.startswith("[")
    if looks_json:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return redact_text(text)
        return json.dumps(redact_data(parsed), ensure_ascii=False, separators=(",", ":"))
    return redact_text(text)


def _binary_has_secret(raw: bytes) -> bool:
    # latin-1 保留每个字节。前面若是非 ASCII 字母，\\b 不会在 Bearer 前断开，所以这里不靠词边界。
    view = raw.decode("latin-1", errors="replace")
    if _JWT.search(view) or _SENSITIVE_PAIR.search(view):
        return True
    return bool(re.search(r"(?i)(?:bearer|basic)\s+[\w.~+/=-]{4,}", view))


def _sanitize_embedded_text(text: str, mime: str | None, encoding: str | None) -> str:
    if (encoding or "").lower() != "base64":
        return _body_text(text, mime)
    try:
        raw = base64.b64decode(text, validate=False)
    except (ValueError, TypeError):
        return redact_text(text)
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        if _binary_has_secret(raw):
            return base64.b64encode(MASK.encode("utf-8")).decode("ascii")
        return text
    cleaned = _body_text(decoded, mime)
    return base64.b64encode(cleaned.encode("utf-8")).decode("ascii")


def _sanitize_content(content: Any) -> Any:
    if not isinstance(content, Mapping):
        return _redact_plain(content)
    new: dict[str, Any] = {}
    mime = content.get("mimeType")
    encoding = content.get("encoding")
    for key, value in content.items():
        if key == "_file":
            continue
        if key == "text" and isinstance(value, str):
            new[key] = _sanitize_embedded_text(value, str(mime) if mime else None, str(encoding) if encoding else None)
        else:
            new[key] = _redact_plain(value)
    if "_file" in content and "text" not in new:
        new["text"] = ""
        new["comment"] = "外部正文未并入，避免把未脱敏附件带进这份 HAR"
    return new


def _sanitize_post(post: Any) -> Any:
    if not isinstance(post, Mapping):
        return _redact_plain(post)
    new: dict[str, Any] = {}
    mime = post.get("mimeType")
    for key, value in post.items():
        if key == "text" and isinstance(value, str):
            new[key] = _body_text(value, str(mime) if mime else None)
        elif key == "params":
            new[key] = _sanitize_named_values(value, cookies=False)
        else:
            new[key] = _redact_plain(value)
    return new


def _sanitize_message(message: Any) -> Any:
    if not isinstance(message, Mapping):
        return _redact_plain(message)
    new: dict[str, Any] = {}
    for key, value in message.items():
        if key in {"url", "redirectURL"} and isinstance(value, str):
            new[key] = sanitize_url(value)
        elif key == "headers":
            new[key] = _sanitize_headers(value)
        elif key == "cookies":
            new[key] = _sanitize_cookies(value)
        elif key == "queryString":
            new[key] = _sanitize_named_values(value, cookies=False)
        elif key == "postData":
            new[key] = _sanitize_post(value)
        elif key == "content":
            new[key] = _sanitize_content(value)
        else:
            new[key] = _redact_plain(value)
    return new


def _sanitize_websocket(message: Any) -> Any:
    if not isinstance(message, Mapping):
        return _redact_plain(message)
    new = {key: _redact_plain(value) for key, value in message.items()}
    data = message.get("data")
    if isinstance(data, str):
        new["data"] = _body_text(data, "application/json" if data.lstrip().startswith(("{", "[")) else None)
    return new


def _sanitize_entry(entry: Any) -> Any:
    if not isinstance(entry, Mapping):
        return _redact_plain(entry)
    new: dict[str, Any] = {}
    for key, value in entry.items():
        if key in {"request", "response"}:
            new[key] = _sanitize_message(value)
        elif key == "_webSocketMessages" and isinstance(value, list):
            new[key] = [_sanitize_websocket(item) for item in value]
        else:
            new[key] = _redact_plain(value)
    return new


def _redact_plain(node: Any) -> Any:
    if isinstance(node, str):
        return redact_text(node)
    if isinstance(node, list):
        return [_redact_plain(item) for item in node]
    if isinstance(node, Mapping):
        return {str(key): _redact_plain(value) for key, value in node.items()}
    return node


def sanitize_har(har: Any) -> dict[str, Any]:
    """返回脱敏后的新对象。原始对象不改。不合格时抛出 HarSanitizeError，不返回半成品。"""
    if not isinstance(har, Mapping) or not isinstance(har.get("log"), Mapping):
        raise HarSanitizeError("不是 HAR：顶层需要对象，且含 log 对象")
    new_log: dict[str, Any] = {}
    for key, value in har["log"].items():
        if key == "entries" and isinstance(value, list):
            new_log[key] = [_sanitize_entry(entry) for entry in value]
        else:
            new_log[key] = _redact_plain(value)
    cleaned = {str(key): _redact_plain(value) if key != "log" else new_log for key, value in har.items()}
    problems = residual_problems(cleaned)
    if problems:
        raise HarSanitizeError("脱敏后仍有敏感内容：" + "、".join(problems))
    return cleaned


def _json_values_dirty(node: Any) -> bool:
    if isinstance(node, Mapping):
        for key, value in node.items():
            if isinstance(key, str) and is_sensitive_key(key):
                if value != MASK:
                    return True
            elif _json_values_dirty(value):
                return True
        return False
    if isinstance(node, list):
        return any(_json_values_dirty(item) for item in node)
    return False


def _text_dirty(text: str, *, mime: str | None = None) -> bool:
    if _JWT.search(text) or _BEARER.search(text) or _URL_USERINFO.search(text) or _SENSITIVE_PAIR.search(text):
        return True
    stripped = text.lstrip()
    if (mime and "json" in mime.lower()) or stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return redact_text(text) != text
        return _json_values_dirty(parsed)
    return redact_text(text) != text


def _named_values_dirty(items: Any, *, cookies: bool) -> bool:
    if not isinstance(items, list):
        return False
    for item in items:
        if not isinstance(item, Mapping) or "value" not in item:
            continue
        value = item.get("value")
        if cookies:
            if value != MASK:
                return True
            continue
        name = str(item.get("name", ""))
        if is_sensitive_key(name) and value != MASK:
            return True
        if isinstance(value, str) and _text_dirty(value):
            return True
    return False


def _message_dirty(message: Any) -> list[str]:
    found: list[str] = []
    if not isinstance(message, Mapping):
        return found
    url = message.get("url") or message.get("redirectURL") or ""
    if isinstance(url, str) and (_URL_USERINFO.search(url) or _SENSITIVE_PAIR.search(url) or _text_dirty(url)):
        found.append("url")
    if _named_values_dirty(message.get("headers"), cookies=False):
        found.append("header")
    if _named_values_dirty(message.get("cookies"), cookies=True):
        found.append("cookie")
    if _named_values_dirty(message.get("queryString"), cookies=False):
        found.append("query")
    post = message.get("postData")
    if isinstance(post, Mapping):
        if _named_values_dirty(post.get("params"), cookies=False):
            found.append("form")
        body = post.get("text")
        mime = post.get("mimeType")
        if isinstance(body, str) and _text_dirty(body, mime=str(mime) if mime else None):
            found.append("request-body")
    content = message.get("content")
    if isinstance(content, Mapping):
        if "_file" in content:
            found.append("external-body")
        body = content.get("text")
        mime = content.get("mimeType")
        encoding = str(content.get("encoding") or "")
        if isinstance(body, str) and encoding.lower() != "base64" and _text_dirty(body, mime=str(mime) if mime else None):
            found.append("response-body")
        if isinstance(body, str) and encoding.lower() == "base64":
            raw = b""
            decoded = ""
            try:
                raw = base64.b64decode(body, validate=False)
                decoded = raw.decode("utf-8")
            except (ValueError, TypeError):
                raw = b""
            except UnicodeDecodeError:
                decoded = ""
            if decoded and _text_dirty(decoded, mime=str(mime) if mime else None):
                found.append("response-body")
            elif raw and not decoded and _binary_has_secret(raw):
                found.append("response-body")
    return found


def residual_problems(har: Any) -> list[str]:
    """返回仍脏的位置类别，不含原始取值。"""
    if not isinstance(har, Mapping) or not isinstance(har.get("log"), Mapping):
        return ["not-har"]
    found: list[str] = []
    entries = har["log"].get("entries") or []
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            for side in ("request", "response"):
                found.extend(_message_dirty(entry.get(side)))
            messages = entry.get("_webSocketMessages") or []
            if isinstance(messages, list):
                for message in messages:
                    data = message.get("data") if isinstance(message, Mapping) else None
                    if isinstance(data, str) and _text_dirty(data):
                        found.append("websocket")
    blob = json.dumps(har, ensure_ascii=False, default=str)
    if _JWT.search(blob) or _BEARER.search(blob) or _URL_USERINFO.search(blob):
        found.append("embedded-secret")
    # 去重并保持顺序
    seen: list[str] = []
    for item in found:
        if item not in seen:
            seen.append(item)
    return seen


def dumps_har(har: Mapping[str, Any]) -> str:
    return json.dumps(har, ensure_ascii=False, indent=2) + "\n"


def write_sanitized(har: Any, output: Path) -> dict[str, Any]:
    if output.suffix != ".har":
        raise HarSanitizeError("输出必须以小写 .har 结尾，避免改扩展名后绕过 gitignore")
    cleaned = sanitize_har(har)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    try:
        temporary.write_text(dumps_har(cleaned), encoding="utf-8")
        temporary.replace(output)
    finally:
        if temporary.exists():
            temporary.unlink()
    return cleaned


def _load_har(path: Path) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HarSanitizeError(f"读不到 HAR：{exc.strerror or exc.__class__.__name__}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HarSanitizeError("HAR 不是合法 JSON，未写出文件") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="脱敏 HAR。未脱敏内容不会被原样写出。")
    parser.add_argument("har", type=Path, help="原始 HAR，只读")
    parser.add_argument("-o", "--output", type=Path, required=True, help="脱敏后的 .har 路径")
    args = parser.parse_args(argv)
    try:
        har = _load_har(args.har)
        cleaned = write_sanitized(har, args.output)
    except HarSanitizeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    entries = cleaned.get("log", {}).get("entries", [])
    count = len(entries) if isinstance(entries, list) else 0
    print(f"已写出脱敏 HAR，条目 {count} 条。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
