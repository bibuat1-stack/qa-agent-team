---
name: api-contract-testing
description: 核对接口契约与实现是否一致。预期必须能指到契约或已确认知识点。不做生产资金写入。
---
# 接口契约测试

验证请求和响应的形状、状态码和字段约定。不扩大授权。

## 步骤

1. 找到本项目权威契约：接口说明、集合或知识点里的字段表。地址见同步总表与本机指针。找不到就写「未找到契约」，不编字段。
2. 对关键路径断言必填字段、类型、枚举和错误码。
3. 单独列出破坏性变更：删字段、改类型、收紧枚举、改状态码含义。
4. 预期必须能指到契约或已确认知识点。无依据标待确认。
5. 能先做接口冒烟就先做接口。界面只覆盖契约盖不住的呈现和状态。

凭证从本机或环境变量读取。不写进会推到 GitHub 的文件，不写进 Grok Bot 聊天。

## HAR 转接口目录

新需求第一次先走 UI。后面能走接口就走接口，改完仍要复核页面。录 HAR 只为整理接口清单，可选，不强制。不要把现有页面脚本改成每次都录，也不要改成接口回放，业务断言照旧。

工具是 har-to-openapi（MIT，https://github.com/jonluca/har-to-openapi）。用 npx 现取，不写进业务依赖。先确认本机 `node -v` 是 22.19 或更高。先脱敏，再转换。这个工具会把抓到的示例写进清单，未脱敏的令牌会进示例。它自带的 redact 不能代替仓库脱敏。`--include-domains` 只写业务域名，逗号分隔，精确到主机名，不带协议、路径或通配符。统计、CDN 和第三方域名不要放进去。正式测试结论仍须当轮打真实接口，不能拿 HAR 回放或生成的清单当通过。

```bash
python tools/sanitize_har.py 原始.har -o 脱敏.har
npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml
```

脱敏脚本是 `tools/sanitize_har.py`。仓库里没有 `sanitize_evidence.py`。规则与 `common.utils` 相同，敏感值换成 `***`。清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，以及全部 Cookie 值（登录态）。保留请求方法、业务路径和非敏感字段形状。未脱敏的 HAR 不得进仓库（`.gitignore` 忽略 `*.har`）。可选录制：`context_kwargs(record_har_path="本次.har")`，不传则不录。生成的清单不是权威契约，也不能当成通过。

## 输出

通过、失败或未跑；契约来源的名称；破坏点列表；证据位置。不在对外正文里写明文凭证。
