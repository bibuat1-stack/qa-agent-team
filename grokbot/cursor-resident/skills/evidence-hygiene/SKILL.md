---
name: evidence-hygiene
description: 截图、抓包、录屏或日志要外发、发给开发或写入聊天前使用。本机留痕、当次报告和结论包不走本技能。外发仍脱敏。
---
# 证据脱敏

只用于外发、发给开发或写入聊天之前。本机留痕、当次报告和结论包按测试证据留原文，不在这里脱敏。

## 外发必须去掉

本账号秘密：会话 Cookie、刷新令牌、接口密钥、授权头、测号密码。一律替换成已脱敏标记。

他人的个人信息：真名、邮箱、手机、地址、人脸。默认打码。

可以保留：追踪号、请求号、时间戳、测试账号的非密码标识、接口路径和响应形状。

## 外发前检查

画面里不要留下网络头、Cookie 面板、地址栏里的令牌，或带 Cookie 的整段命令。抓包和文本里的 Cookie 和授权头先替换，再附上。未处理的标「不可外发」。

资金类截图额外看金额和真实用户标识。

Grok Bot 聊天、Notion 知识库正文、会推到 GitHub 的文件，仍不写明文凭证。本机留痕和当次报告不受这一条限制。

## HAR 转接口目录

抓包要外发、写入聊天，或转成接口清单时，先跑 `tools/sanitize_har.py`。本机留痕仍可留原始 HAR，但原始文件不得进仓库。仓库里没有 `sanitize_evidence.py`。

新需求第一次先走 UI。后面能走接口就走接口，改完仍要复核页面。录 HAR 可选，不强制。不要把现有页面脚本改成每次都录，也不要改成接口回放。

工具是 har-to-openapi（MIT，https://github.com/jonluca/har-to-openapi）。用 npx 现取，不写进业务依赖。先确认本机 `node -v` 是 22.19 或更高。先脱敏，再转换。这个工具会把抓到的示例写进清单，未脱敏的令牌会进示例。它自带的 redact 不能代替仓库脱敏。`--include-domains` 只写业务域名，逗号分隔，精确到主机名，不带协议、路径或通配符。统计、CDN 和第三方域名不要放进去。正式测试结论仍须当轮打真实接口，不能拿 HAR 回放或生成的清单当通过。

```bash
python tools/sanitize_har.py 原始.har -o 脱敏.har
npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml
```

规则与 `common.utils` 相同，敏感值换成 `***`，不要另用一套标记。清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，以及全部 Cookie 值（登录态）。保留请求方法、业务路径和非敏感字段形状。未脱敏的 HAR 不得进仓库（`.gitignore` 忽略 `*.har`）。可选录制：`context_kwargs(record_har_path="本次.har")`，不传则不录。

## 输出

列出已可外发的文件位置。未处理的单独标出，不附上。
