#!/usr/bin/env bash
# 确保调优专项 4 样工具在云电脑上可用。缺了才装，已装则跳过。
# 不装 Gitleaks，不启动 webhook-tester 服务，不执行 rtk init，不装默认的 rtk（带 BUSL 部分）。
# 失败时把原因打到 stderr，退出码非 0；由 qa-ready 记日志后继续。
set -euo pipefail

QA_ROOT="${QA_ROOT:-/workspace/qa}"
BIN_DIR="${BIN_DIR:-$QA_ROOT/bin}"
VENV="${TUNE_VENV:-$QA_ROOT/lib/tune-venv}"
TMP_DIR="${TMPDIR:-/tmp}/tune-tools-dl"

M2S_VER="0.15.0"
PIXELMATCH_VER="0.4.0"
PILLOW_MIN="10"
WEBHOOK_VER="2.3.0"
WEBHOOK_URL="https://github.com/tarampampam/webhook-tester/releases/download/v2.3.0/webhook-tester-linux-amd64"
WEBHOOK_SHA="bd1716479bbbfee42beca8514b0e13d1b259e63e89348cd9f8fbc2f97e1f040f"
WEBHOOK_SIZE="19226786"
RTK_VER="1.3.0"
RTK_TGZ_URL="https://github.com/rtk-ai/rtk/releases/download/v1.3.0/rtk-oss-x86_64-unknown-linux-musl.tar.gz"
RTK_TGZ_SHA="e24a74d05cc66fe7e4eaa31421198314bbb68ad434570141808c58ee2bf4035a"
RTK_BIN_SHA="910c6656f8a6e1d06cf9c23d1722b38e2fa384b2e131daf7003723644c17464f"
export M2S_VER PIXELMATCH_VER

mkdir -p "$BIN_DIR" "$QA_ROOT/lib" "$TMP_DIR"

sha256_of() {
  sha256sum "$1" | awk '{print $1}'
}

need_python_tools() {
  [ -x "$VENV/bin/python" ] || return 0
  if "$VENV/bin/python" - <<'CHECK'
import importlib.metadata as m
import sys
import os
m2s = os.environ["M2S_VER"]
pm = os.environ["PIXELMATCH_VER"]
def ver(name):
    try:
        return m.version(name)
    except m.PackageNotFoundError:
        return ""
ok = ver("mitmproxy2swagger") == m2s and ver("pixelmatch") == pm
try:
    import PIL  # noqa: F401
except Exception:
    ok = False
sys.exit(0 if ok else 1)
CHECK
  then
    return 1
  fi
  return 0
}

install_python_tools() {
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -U pip
  "$VENV/bin/pip" install "mitmproxy2swagger==$M2S_VER" "pixelmatch==$PIXELMATCH_VER" "Pillow>=$PILLOW_MIN"
}

write_wrappers() {
  cat > "$BIN_DIR/mitmproxy2swagger" <<WRAP
#!/bin/bash
exec "$VENV/bin/mitmproxy2swagger" "\$@"
WRAP
  chmod +x "$BIN_DIR/mitmproxy2swagger"
}

need_webhook() {
  [ -x "$BIN_DIR/webhook-tester" ] || return 0
  [ "$(sha256_of "$BIN_DIR/webhook-tester")" = "$WEBHOOK_SHA" ] || return 0
  return 1
}

install_webhook() {
  local out="$TMP_DIR/webhook-tester-linux-amd64"
  curl -fL --retry 3 -o "$out" "$WEBHOOK_URL"
  local size
  size=$(stat -c%s "$out")
  [ "$size" = "$WEBHOOK_SIZE" ]
  [ "$(sha256_of "$out")" = "$WEBHOOK_SHA" ]
  install -m 0755 "$out" "$BIN_DIR/webhook-tester"
}

need_rtk() {
  [ -x "$BIN_DIR/rtk-oss" ] || return 0
  [ "$(sha256_of "$BIN_DIR/rtk-oss")" = "$RTK_BIN_SHA" ] || return 0
  return 1
}

install_rtk() {
  local tgz="$TMP_DIR/rtk-oss-x86_64-unknown-linux-musl.tar.gz"
  local dir="$TMP_DIR/rtk-oss"
  curl -fL --retry 3 -o "$tgz" "$RTK_TGZ_URL"
  [ "$(sha256_of "$tgz")" = "$RTK_TGZ_SHA" ]
  rm -rf "$dir"
  mkdir -p "$dir"
  tar -xzf "$tgz" -C "$dir"
  local bin
  bin=$(find "$dir" -type f -executable | head -n 1)
  [ -n "$bin" ]
  install -m 0755 "$bin" "$BIN_DIR/rtk-oss"
  [ "$(sha256_of "$BIN_DIR/rtk-oss")" = "$RTK_BIN_SHA" ]
}

if pgrep -x webhook-tester >/dev/null 2>&1; then
  echo "ensure-tune-tools: webhook-tester is already running; this script will not start or stop it" >&2
fi

if ! need_python_tools; then
  echo "ensure-tune-tools: python tools already present"
else
  echo "ensure-tune-tools: installing mitmproxy2swagger $M2S_VER and pixelmatch $PIXELMATCH_VER"
  install_python_tools
fi
write_wrappers

if ! need_webhook; then
  echo "ensure-tune-tools: webhook-tester already present"
else
  echo "ensure-tune-tools: installing webhook-tester $WEBHOOK_VER"
  install_webhook
fi

if ! need_rtk; then
  echo "ensure-tune-tools: rtk-oss already present"
else
  echo "ensure-tune-tools: installing rtk-oss $RTK_VER"
  install_rtk
fi

# 自检，不启动服务、不执行 rtk init
"$BIN_DIR/mitmproxy2swagger" --help >/dev/null
"$VENV/bin/python" -c "from pixelmatch.contrib.PIL import pixelmatch; from PIL import Image"
"$BIN_DIR/webhook-tester" --version >/dev/null
"$BIN_DIR/rtk-oss" --version >/dev/null
echo "ensure-tune-tools: ok mitmproxy2swagger=$M2S_VER pixelmatch=$PIXELMATCH_VER webhook-tester=$WEBHOOK_VER rtk-oss=$RTK_VER"
