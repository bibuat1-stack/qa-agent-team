---
name: browser-qa
description: 对已部署的前台或后台做发布后冒烟和交互走查。结论只用通过、失败、阻塞、未测、未验证。默认只读，不碰资金写入。
---
# 浏览器走查

对已授权的测试环境做冒烟和交互核对。正式可重复路径以仓库脚本为准，并加载 automation-regression。探路见 box-ui-speed。

目标地址必须是本项目已授权环境。不确定就停。

## 边界

默认只读。充值、提现、下注、领奖、绑卡、删数、生产真实资金写入禁止。生产上禁止提交的操作这里也不做。

外发截图和抓包按 evidence-hygiene。本机留痕和当次报告按测试证据留原文。

## 冒烟

打开目标。看控制台里本项目的关键错误，滤掉无关第三方噪音。看关注接口有没有四字头或五字头。留首屏截图。没有性能工具就标未测，不编指标。

## 交互

主导航和关键入口按当次编号走，不擅自扩测。表单的有效输入和无效输入都要有依据才写期望。登录只用当次测号。

## 视觉

按任务需要的宽度截图。没有基线就写「无基线，无法视觉对比」，禁止静默写通过。明显溢出、缺控件、错位记缺陷候选，先按测试证据过滤。

## HAR 转接口目录

新需求第一次先走 UI。后面能走接口就走接口，改完仍要复核页面。录 HAR 只为整理接口清单，可选，不强制。不要把现有页面脚本改成每次都录，也不要改成接口回放，业务断言照旧。

工具是 har-to-openapi（MIT，https://github.com/jonluca/har-to-openapi）。用 npx 现取，不写进业务依赖。先确认本机 `node -v` 是 22.19 或更高。先脱敏，再转换。这个工具会把抓到的示例写进清单，未脱敏的令牌会进示例。它自带的 redact 不能代替仓库脱敏。`--include-domains` 只写业务域名，逗号分隔，精确到主机名，不带协议、路径或通配符。统计、CDN 和第三方域名不要放进去。正式测试结论仍须当轮打真实接口，不能拿 HAR 回放或生成的清单当通过。

```bash
python tools/sanitize_har.py 原始.har -o 脱敏.har
npx --yes har-to-openapi 脱敏.har --include-domains 业务域名 --output openapi.yaml
```

脱敏脚本是 `tools/sanitize_har.py`。仓库里没有 `sanitize_evidence.py`。规则与 `common.utils` 相同，敏感值换成 `***`。清掉 Authorization、Cookie、Set-Cookie、token、session、password、api key，以及全部 Cookie 值（登录态）。保留请求方法、业务路径和非敏感字段形状。未脱敏的 HAR 不得进仓库（`.gitignore` 忽略 `*.har`）。可选录制：`context_kwargs(record_har_path="本次.har")`，不传则不录。详情见仓库根 `AGENTS.md`。

## 结论

只许：通过、失败、阻塞、未测、未验证。每条挂证据位置。无证据不算测过。
