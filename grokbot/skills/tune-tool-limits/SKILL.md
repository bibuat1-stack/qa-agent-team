---
name: 调优开源工具使用限制
description: 使用 mitmproxy2swagger、pixelmatch、webhook-tester 或 rtk-oss 时先看。说明怎么装、用在哪、以及使用限制。不用于点页面或跑业务测试本身。
---

云电脑已装 4 样调优开源工具。开工检查缺了再补，不默认每次重装。不装 Gitleaks。聊天、仓库、技能、记忆里不写密钥。

## 一、怎么装（缺了才装）

云电脑上跑：

```bash
bash /workspace/qa/bin/ensure-tune-tools.sh
```

工作开工时由 `/workspace/qa/qa-ready.sh` 自动调这个脚本。失败记进 `/workspace/qa/runs/bootstrap-error.log`，不拦开工。

独立虚拟环境在 `/workspace/qa/lib/tune-venv`。命令：

- `/workspace/qa/bin/mitmproxy2swagger`（固定 0.15.0）
- 在该虚拟环境里 `from pixelmatch.contrib.PIL import pixelmatch`（pixelmatch 0.4.0，另需 Pillow）
- `/workspace/qa/bin/webhook-tester`（固定 2.3.0）
- `/workspace/qa/bin/rtk-oss`（固定 1.3.0，只装开源版）

禁止：不装 Gitleaks；不装默认的 `rtk` 命令（带 BUSL 部分）；开工脚本不要启动 webhook-tester 服务，不要执行 `rtk init`。

## 二、mitmproxy2swagger

用处：把 HAR（浏览器或 Playwright）转成 OpenAPI 草稿，供接口回归起稿。

限制：

- 产出只当草稿，不当验收依据。
- 状态码可能写错（例如实际 201 被写成 200），要回 HAR 核对。
- `--examples` 或 `--headers` 可能把令牌写进草稿。对外或写进仓库前要去敏。仓库、聊天、技能、记忆不写密钥。

## 三、pixelmatch

用处：整页或区域截图对比。Playwright Python 的 PageAssertions 没有 `to_have_screenshot`；现有画布测试用 OpenCV 做模板匹配，不做全图差异。

限制：

- 阈值定了以后，不为了跑绿调高。
- 基准图按站点和窗口尺寸分开存。
- 对比前掩掉倒计时、余额等动态区域，避免误报。

## 四、webhook-tester

用处：在测试环境收测试商户的回调，核对不同商户不串单。

限制：

- 只用在测试环境的测试商户，不用生产、不用真实商户。
- 改回调地址是写操作，要当次授权；改之前记下原地址，测完改回。
- 不要默认对外开公网服务。用完关掉进程。

## 五、rtk-oss

用处：把过长的失败日志压短，供查看。命令名是 `rtk-oss`。

限制：

- 取证和要贴进报告的命令不走它，原始输出才算证据。
- 不要执行 `rtk init`。
- 只用开源版。不要装、不要调默认的 `rtk`。
