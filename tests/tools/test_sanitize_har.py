"""HAR 脱敏。样例里的口令和令牌都是编出来的，不是真实凭证。"""
from __future__ import annotations

import base64
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("sanitize_har", ROOT / "tools" / "sanitize_har.py")
har_tool = importlib.util.module_from_spec(SPEC)
sys.modules["sanitize_har"] = har_tool
assert SPEC.loader is not None
SPEC.loader.exec_module(har_tool)

TOKEN = "TESTTOKEN-not-a-real-secret"
COOKIE = "TESTCOOKIE-not-a-real-secret"
PASSWORD = "TESTPASSWORD-not-a-real-secret"
JWT = "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ0ZXN0In0.dGVzdHNpZw"
PATH = "/api/fund/orders/1001"
SECRETS = (TOKEN, COOKIE, PASSWORD, JWT)


def _sample() -> dict:
    body = {
        "password": PASSWORD,
        "accessToken": TOKEN,
        "orderId": "1001",
        "status": "OPEN",
        "备注": "待付款",
    }
    encoded = base64.b64encode(json.dumps({"token": TOKEN}, ensure_ascii=False).encode("utf-8")).decode("ascii")
    binary_secret = base64.b64encode(b"\xffBearer " + TOKEN.encode("ascii")).decode("ascii")
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode("ascii")
    return {
        "log": {
            "version": "1.2",
            "entries": [
                {
                    "request": {
                        "method": "POST",
                        "url": f"https://user:{PASSWORD}@api.example.com{PATH}?token={TOKEN}&page=2",
                        "headers": [
                            {"name": "Authorization", "value": f"Bearer {TOKEN}"},
                            {"name": "Cookie", "value": f"session={COOKIE}; lang=zh"},
                            {"name": "Content-Type", "value": "application/json"},
                            {"name": "X-Request-Id", "value": "req-1001"},
                        ],
                        "cookies": [{"name": "session", "value": COOKIE, "path": "/", "httpOnly": True}],
                        "queryString": [
                            {"name": "token", "value": TOKEN},
                            {"name": "page", "value": "2"},
                        ],
                        "postData": {
                            "mimeType": "application/json",
                            "text": json.dumps(body, ensure_ascii=False),
                            "params": [{"name": "password", "value": PASSWORD}],
                        },
                    },
                    "response": {
                        "status": 200,
                        "headers": [{"name": "Set-Cookie", "value": f"session={COOKIE}; Path=/; HttpOnly"}],
                        "cookies": [{"name": "session", "value": COOKIE}],
                        "content": {"mimeType": "application/json", "text": json.dumps(body, ensure_ascii=False)},
                        "redirectURL": f"https://api.example.com{PATH}?token={TOKEN}",
                    },
                    "_webSocketMessages": [{"type": "receive", "data": json.dumps({"ticket": "keep", "token": TOKEN})}],
                },
                {
                    "request": {"method": "GET", "url": f"https://cdn.example.com{PATH}", "headers": []},
                    "response": {
                        "status": 200,
                        "content": {
                            "mimeType": "application/json",
                            "encoding": "base64",
                            "text": encoded,
                        },
                    },
                },
                {
                    "request": {"method": "GET", "url": "https://api.example.com/static/pixel", "headers": []},
                    "response": {
                        "status": 200,
                        "content": {"mimeType": "image/png", "encoding": "base64", "text": binary_secret},
                    },
                },
                {
                    "request": {"method": "GET", "url": "https://api.example.com/static/ok.png", "headers": []},
                    "response": {
                        "status": 200,
                        "content": {"mimeType": "image/png", "encoding": "base64", "text": png, "_file": "sidecars/raw.json"},
                    },
                },
            ],
        }
    }


def test_sanitize_keeps_shape_and_drops_secrets():
    original = _sample()
    cleaned = har_tool.sanitize_har(original)
    text = har_tool.dumps_har(cleaned)
    for secret in SECRETS:
        assert secret not in text
    assert original["log"]["entries"][0]["request"]["headers"][0]["value"] == f"Bearer {TOKEN}"

    entry = cleaned["log"]["entries"][0]
    request = entry["request"]
    assert request["method"] == "POST"
    assert PATH in request["url"]
    assert "page=2" in request["url"]
    assert "user:" not in request["url"]
    assert request["headers"][0] == {"name": "Authorization", "value": "***"}
    assert request["headers"][1]["value"] == "***"
    assert request["headers"][2]["value"] == "application/json"
    assert request["headers"][3]["value"] == "req-1001"
    assert request["cookies"][0]["name"] == "session"
    assert request["cookies"][0]["value"] == "***"
    assert request["cookies"][0]["httpOnly"] is True
    assert request["queryString"][0]["value"] == "***"
    assert request["queryString"][1] == {"name": "page", "value": "2"}

    posted = json.loads(request["postData"]["text"])
    assert posted["password"] == "***"
    assert posted["accessToken"] == "***"
    assert posted["orderId"] == "1001"
    assert posted["status"] == "OPEN"
    assert posted["备注"] == "待付款"
    assert request["postData"]["params"][0]["value"] == "***"

    response = entry["response"]
    assert response["status"] == 200
    assert response["headers"][0]["name"] == "Set-Cookie"
    assert response["headers"][0]["value"] == "***"
    assert response["cookies"][0]["value"] == "***"
    assert PATH in response["redirectURL"]
    assert TOKEN not in response["redirectURL"]
    echoed = json.loads(response["content"]["text"])
    assert echoed["status"] == "OPEN"
    assert echoed["accessToken"] == "***"

    socket_data = json.loads(entry["_webSocketMessages"][0]["data"])
    assert socket_data["token"] == "***"
    assert socket_data["ticket"] == "keep"

    decoded = base64.b64decode(cleaned["log"]["entries"][1]["response"]["content"]["text"]).decode("utf-8")
    assert TOKEN not in decoded
    assert json.loads(decoded)["token"] == "***"

    hidden = cleaned["log"]["entries"][2]["response"]["content"]["text"]
    assert TOKEN not in base64.b64decode(hidden).decode("utf-8", errors="replace")

    png_entry = cleaned["log"]["entries"][3]["response"]["content"]
    assert png_entry["text"] == base64.b64encode(b"\x89PNG\r\n\x1a\n").decode("ascii")
    assert "_file" not in png_entry
    assert har_tool.residual_problems(cleaned) == []


def test_cli_writes_har_and_refuses_bad_input(tmp_path):
    source = tmp_path / "raw.har"
    source.write_text(json.dumps(_sample()), encoding="utf-8")
    output = tmp_path / "clean.har"
    assert har_tool.main([str(source), "-o", str(output)]) == 0
    written = output.read_text(encoding="utf-8")
    for secret in SECRETS:
        assert secret not in written
    assert PATH in written
    assert source.read_text(encoding="utf-8").count(TOKEN) >= 1

    rejected = tmp_path / "nope.har"
    bad = tmp_path / "bad.har"
    bad.write_text("{not-json", encoding="utf-8")
    assert har_tool.main([str(bad), "-o", str(rejected)]) == 2
    assert not rejected.exists()

    renamed = tmp_path / "clean.json"
    assert har_tool.main([str(source), "-o", str(renamed)]) == 2
    assert not renamed.exists()


def test_same_path_replaces_with_sanitized_copy(tmp_path):
    target = tmp_path / "session.har"
    target.write_text(json.dumps(_sample()), encoding="utf-8")
    assert har_tool.main([str(target), "-o", str(target)]) == 0
    text = target.read_text(encoding="utf-8")
    for secret in SECRETS:
        assert secret not in text
    assert not (tmp_path / "session.har.tmp").exists()


def test_har_files_are_gitignored():
    completed = subprocess.run(
        ["git", "check-ignore", "--stdin"],
        input="traces/session.har\ntraces/session.har.tmp\n",
        text=True,
        capture_output=True,
        cwd=ROOT,
        check=False,
    )
    assert completed.returncode == 0
    ignored = set(completed.stdout.splitlines())
    assert ignored == {"traces/session.har", "traces/session.har.tmp"}


def test_form_login_keeps_the_path_and_masks_the_password():
    raw = {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "POST",
                        "url": "https://api.example.com/api/login",
                        "headers": [{"name": "Content-Type", "value": "application/x-www-form-urlencoded"}],
                        "postData": {
                            "mimeType": "application/x-www-form-urlencoded",
                            "text": f"username=tester&password={PASSWORD}",
                        },
                    }
                }
            ]
        }
    }
    cleaned = har_tool.sanitize_har(raw)
    request = cleaned["log"]["entries"][0]["request"]
    assert request["url"] == "https://api.example.com/api/login"
    assert PASSWORD not in request["postData"]["text"]
    assert "username=tester" in request["postData"]["text"]
    assert "password=***" in request["postData"]["text"]


def test_residual_check_flags_unsanitized_header_without_echoing_it():
    dirty = {"log": {"entries": [{"request": {"headers": [{"name": "Authorization", "value": f"Bearer {TOKEN}"}]}}]}}
    problems = har_tool.residual_problems(dirty)
    assert "header" in problems
    assert TOKEN not in " ".join(problems)
