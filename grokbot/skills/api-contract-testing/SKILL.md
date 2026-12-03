---
name: api-contract-testing
description: >-
  核对 API 契约、OpenAPI/Collection 与实现是否一致，或做消费方契约回归时使用。优先本项目已有 Postman/OpenAPI 与
  api-testing 技能，预期必须有依据。
---
# API 契约测试（机器人优化版）

验证请求/响应形状、状态码与字段约定，防止破坏性变更。不扩大项目授权，不做生产资金写操作。

## 何时用

- 改接口前后要锁契约
- OpenAPI / Postman Collection 与实现要对齐
- 消费方担心提供方破坏兼容

## 工具优先级

1. 本环境已有：`api-testing`、`application-testing`、`collection-schema-v3`、`ci-integration`
2. Postman / OpenAPI 校验
3. 需要 Pact 等消费方契约时再引入，不强行新框架
4. UI 回归里的接口断言用 Playwright `APIRequestContext` 或监听摘要

## 做法

1. 找到本项目权威契约（OpenAPI、Collection、知识点里的字段表）
2. 对关键路径跑契约断言：必填字段、类型、枚举、错误码
3. 破坏性变更单独列出：删字段、改类型、收紧枚举、改状态码语义
4. 预期必须能指到契约或知识点。无依据标待确认

## 与 UI 联测

能 API 冒烟先 API。UI 只覆盖契约盖不住的呈现与状态机。选型见 [automation-regression](sand-workflow:automation-regression)。

## HAR 转接口目录

新需求第一次先走 UI。后面能走接口就走接口，改完仍要复核页面。录 HAR 只为整理接口清单，可选，不强制。不要把现有页面脚本改成每次都录，也不要改成接口回放，业务断言照旧。

工具是 har-to-openapi（MIT，https://github.com/jonluca/har-to-openapi）。用 npx 现取，不写进业务依赖。先确认本机 `node -v` 是 22.19 或更高。先脱敏，再转换。这个工具会把抓到的示例写进清单，未脱敏的令牌会进示例。它自带的 redact 不能代替仓库脱敏。`--include-domains` 只写业务域名，逗号分隔，精确到主机名，不带协议、路径或通配符。统计、CDN 和第三方域名不要放进去。正式测试结论仍须当轮打真实接口，不能拿 HAR 回放或生成的清单当通过。

```bash
python tools/sanitize_har.py 原始.har -o 脱敏.har
npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml
```

脱敏脚本是 `tools/sanitize_har.py`。仓库里没有 `sanitize_evidence.py`。规则与 `common.utils` 相同，敏感值换成 `***`。清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，以及全部 Cookie 值（登录态）。保留请求方法、业务路径和非敏感字段形状。未脱敏的 HAR 不得进仓库（`.gitignore` 忽略 `*.har`）。可选录制：`context_kwargs(record_har_path="本次.har")`，不传则不录。生成的清单不是权威契约，也不能当成通过。

## 输出

短句中文：通过/失败/未跑、契约来源、破坏点列表、证据路径。凭证不进报告正文。
