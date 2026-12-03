---
name: evidence-hygiene
description: >-
  截图、HAR、录屏、日志要外发或写入报告前使用。脱敏 Cookie、Authorization 与他人 PII。测号密码不再一律脱敏。保留对排查有用的 trace id
  与请求形状。密钥类仍不外写。
---
# 证据脱敏（机器人优化版）

截图、HAR、录屏、终端摘录外发或写入 Notion、聊天前，用本技能处理密钥类和他人 PII。测试账密可以留在报告、聊天、Notion 和记忆里。本技能不扩大授权。密钥类仍禁止复制、删除、重置、改值。

## 原则

证据是为了让人能信与能跟。多出来的活 Cookie、真用户 PII、无用内部细节不要带出去。

## 两类敏感

1. **密钥类**：会话 Cookie、OAuth/refresh、API key、Authorization → 一律脱敏。测号密码不在此列
2. **他人 PII**：真名、邮箱、手机、地址、人脸 → 默认打码。演示跨账号影响时也尽量最小化

可保留：trace id、request id、时间戳、测试账号和密码、接口路径与响应形状、非会话类分析 Cookie

## 截图前检查

- Network Headers / Application Cookies 面板不在画面内
- 地址栏无 token 查询串
- 终端无 `Copy as cURL` 带 Cookie 的整段
- 拍完全分辨率再搜 Cookie 名与值前缀，有则打黑条

## HAR 转接口目录

不要整份未脱敏的 HAR 丢进聊天或仓库。仓库里没有 `sanitize_evidence.py`。用 `tools/sanitize_har.py`，标记与 `common.utils` 相同，是 `***`，不要再写成另一套。

新需求第一次先走 UI。后面能走接口就走接口，改完仍要复核页面。录 HAR 可选，不强制。不要把现有页面脚本改成每次都录，也不要改成接口回放。

工具是 har-to-openapi（MIT，https://github.com/jonluca/har-to-openapi）。用 npx 现取，不写进业务依赖。先确认本机 `node -v` 是 22.19 或更高。先脱敏，再转换。这个工具会把抓到的示例写进清单，未脱敏的令牌会进示例。它自带的 redact 不能代替仓库脱敏。`--include-domains` 只写业务域名，逗号分隔，精确到主机名，不带协议、路径或通配符。统计、CDN 和第三方域名不要放进去。正式测试结论仍须当轮打真实接口，不能拿 HAR 回放或生成的清单当通过。

```bash
python tools/sanitize_har.py 原始.har -o 脱敏.har
npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml
```

清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，以及全部 Cookie 值（登录态）。上面说的非会话类分析 Cookie，名字可以留，值仍然换成 `***`。口令也换成 `***`，因为示例会进接口清单。这不把 HAR 当成账密本；测试账密仍按原约定记在账号本和文档里。保留请求方法、业务路径和非敏感字段形状。未脱敏的 HAR 不得进仓库（`.gitignore` 忽略 `*.har`）。可选录制：`context_kwargs(record_har_path="本次.har")`，不传则不录。

## 与项目约定

- 对外通知、Notion、记忆：可以写测试账密。仍禁止密钥类密文、验证码、token、Cookie、API key、Authorization
- 本地留痕可按方便记，但外发前必须过本技能
- 资金类截图额外检查金额与真实用户标识

## 输出

确认已脱敏的文件路径列表。未 scrub 的标「不可外发」。
