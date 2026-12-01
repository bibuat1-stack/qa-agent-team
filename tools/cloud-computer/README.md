# 云电脑共用脚本备份

这里是云电脑 `/workspace/qa/` 上共用脚本的仓库副本。方案正文、登录态、租约样本、测号、密钥、表链接和对话链接都不放进本仓库。

云电脑上的运行位置：

| 仓库里的文件 | 拷到 |
| --- | --- |
| `qa-ready.sh` | `/workspace/qa/qa-ready.sh` |
| `bin/box_health.py` | `/workspace/qa/bin/box_health.py` |
| `bin/html_report.py` | `/workspace/qa/bin/html_report.py` |
| `bin/bug_report.py` | `/workspace/qa/bin/bug_report.py` |
| `bin/report_common.py` | `/workspace/qa/bin/report_common.py` |
| `bin/browser_defaults.py` | `/workspace/qa/bin/browser_defaults.py` |
| `bin/open_direct_headed.py` | `/workspace/qa/bin/open_direct_headed.py` |
| `bin/README-browser.md` | `/workspace/qa/bin/README-browser.md` |
| `bin/ensure-tune-tools.sh` | `/workspace/qa/bin/ensure-tune-tools.sh` |

拷贝示例（在仓库根目录执行，不跑 apt，也不调用 `bootstrap_bot_computer.sh`）：

```bash
mkdir -p /workspace/qa/bin
install -m 0755 tools/cloud-computer/qa-ready.sh /workspace/qa/qa-ready.sh
install -m 0755 tools/cloud-computer/bin/box_health.py /workspace/qa/bin/box_health.py
install -m 0755 tools/cloud-computer/bin/html_report.py /workspace/qa/bin/html_report.py
install -m 0755 tools/cloud-computer/bin/bug_report.py /workspace/qa/bin/bug_report.py
install -m 0755 tools/cloud-computer/bin/report_common.py /workspace/qa/bin/report_common.py
install -m 0755 tools/cloud-computer/bin/browser_defaults.py /workspace/qa/bin/browser_defaults.py
install -m 0755 tools/cloud-computer/bin/open_direct_headed.py /workspace/qa/bin/open_direct_headed.py
install -m 0644 tools/cloud-computer/bin/README-browser.md /workspace/qa/bin/README-browser.md
# ensure-tune-tools.sh 只在运行位置还没有时拷贝，不覆盖已有本机脚本
if [ ! -e /workspace/qa/bin/ensure-tune-tools.sh ]; then
  install -m 0755 tools/cloud-computer/bin/ensure-tune-tools.sh /workspace/qa/bin/ensure-tune-tools.sh
fi
```

`bin/browser_defaults.py`、`bin/open_direct_headed.py` 和 `bin/README-browser.md` 是浏览器默认脚本的仓库副本。现网仍运行 `/workspace/qa/bin/` 里的同名文件。UI 回归默认无头；有头窗口默认 1920×1200。不要改平台桌面 Chrome，也不要改 8791。不要把测号或代理密码写进这些文件。用法见 `bin/README-browser.md`。

`qa-ready.sh` 缺 pytest 才安装仓库依赖，缺 Chromium 只执行 `playwright install chromium`（不加 `--with-deps`）。另外检查 pyotp、playwright-cli 和 agent-browser；后两个装到 `~/.local`，不需要 root。`/workspace/qa/bin` 会放进当前进程的 PATH，并在 `~/.bashrc` 里留一行。安装失败只把最后 30 行写入 `/workspace/qa/runs/bootstrap-error.log`，然后继续。

`bin/ensure-tune-tools.sh` 只补已在云电脑装好的 4 样调优工具，缺了才装：mitmproxy2swagger 0.15.0、pixelmatch 0.4.0（另需 Pillow）、webhook-tester 2.3.0、rtk-oss 1.3.0（只装开源版）。`qa-ready.sh` 在运行位置还没有这份脚本、且仓库里已有时才拷过去，不覆盖已有本机脚本；然后用 `run_or_log` 执行，失败记日志后继续，不拦开工。不装 Gitleaks，不装默认的 `rtk`（带 BUSL），不启动 webhook-tester，不执行 `rtk init`。使用限制见 `grokbot/skills/tune-tool-limits/SKILL.md`。

默认不跑体检。`--health` 才运行 `box_health.py`，`--clean` 才带清理；体检失败不改变 `qa-ready.sh` 的退出码。

`box_health.py` 的提示门槛是 2048 MiB。低于门槛时只在摘要里提示总控，退出码仍是 0，不拦截开工、开浏览器或收尾。每次把 SwapFree 写进摘要和 `health.jsonl`。`--clean` 只删除过期租约文件和没有进程引用的临时浏览器配置，不结束任何进程。

`html_report.py` 读当前目录的 `results.jsonl`，按「需求简称-上海时间-report.html」写到同目录，不再默认 `report.html`。有缺陷时同目录再写出同一前缀的 `*-bugs.html` 和 `*-bugs.md`。`bug_report.py` 与 `report_common.py` 必须和它放在同一目录，否则无法互相导入。图片用 data URI 嵌进文件；提供 `box` 时在图上画红框，白话写在图旁。不要把 `secrets` 或 `leases` 里的文件交给它。

本地核对（不进 CI 的用例收集）：

```bash
python3 tools/cloud-computer/check_backup.py
```
