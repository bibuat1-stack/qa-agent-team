"""生成一张标成测试数据的付款凭证 PNG，供新资金撮合充值页做上传试用。

在仓库根目录运行：python grokbot/scripts/nova/make_test_voucher.py --amount 100.00 --payer 测试付款人 --paid-at 2026-12-01T08:15:00+08:00 --output /tmp/nova-test-voucher.png
本脚本不读取密钥、令牌、Cookie、密码或账号文件。参数表见同目录 README.md。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WIDTH = 960
HEIGHT = 1360

TITLE = "测试付款凭证"
SUBTITLE = "测试用图 · 不是银行或支付宝回单"
AMOUNT_LABEL = "金额"
AMOUNT_NOTE = "测试金额，不会发生真实扣款"
STAMP_TOP = "仅供测试"
STAMP_BOTTOM = "TEST ONLY"
WATERMARK = "QA TEST    测试数据"
FOOTER_LINES = (
    "本图由测试脚本生成，只用于上传试用。",
    "姓名、账号、订单号和金额都是测试占位。",
    "不能当作真实付款证明。",
)
ROW_LABELS = ("付款人", "付款时间", "订单号", "收款方", "收款账号")

PAPER = (231, 225, 214)
CARD = (255, 252, 247)
INK = (31, 36, 48)
MUTED = (90, 98, 110)
LINE = (222, 214, 202)
HEADER = (30, 42, 56)
HEADER_SUB = (213, 221, 230)
ACCENT = (185, 78, 42)
AMOUNT = (140, 48, 22)
STAMP = (168, 42, 36)
FOOTER_BG = (245, 239, 230)
WHITE = (255, 255, 255)

DEFAULT_AMOUNT = "100.00"
DEFAULT_PAYER = "测试付款人"
DEFAULT_ORDER = "TEST-ORDER"
DEFAULT_PAYEE = "测试收款方"
DEFAULT_ACCOUNT = "TEST-PAYEE-PLACEHOLDER"
SELF_CHECK_PAID_AT = "2026-12-01T08:00:00+08:00"

FONT_FILES = (
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
)
FONT_FAMILIES = (
    "WenQuanYi Micro Hei",
    "WenQuanYi Zen Hei",
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "Source Han Sans SC",
    "Microsoft YaHei",
    "SimHei",
    "PingFang SC",
    "Droid Sans Fallback",
)


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def shanghai_tz():
    try:
        return ZoneInfo("Asia/Shanghai")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=8))


SHANGHAI = shanghai_tz()


@dataclass(frozen=True)
class Voucher:
    amount: str
    payer: str
    paid_at: datetime
    order_no: str
    payee: str
    payee_account: str

    def paid_at_text(self) -> str:
        return self.paid_at.strftime("%Y-%m-%d %H:%M:%S") + " (UTC+8)"

    def rows(self) -> tuple[tuple[str, str], ...]:
        values = (
            self.payer,
            self.paid_at_text(),
            self.order_no,
            self.payee,
            self.payee_account,
        )
        return tuple(zip(ROW_LABELS, values))


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(repo_root())
    except ValueError:
        return False
    return True


def parse_amount(text: str) -> str:
    raw = text.strip()
    if not re.fullmatch(r"[0-9]+(\.[0-9]{1,2})?", raw):
        fail("金额需要是大于 0 的数字，最多两位小数。示例：100.00")
    value = Decimal(raw)
    if value <= 0 or value > Decimal("99999999.99"):
        fail("金额需要大于 0，并且不超过 99999999.99。")
    return f"{value:.2f}"


def parse_plain(text: str, label: str, limit: int) -> str:
    cleaned = " ".join(text.split())
    if not cleaned:
        fail(f"{label}不能为空。")
    if len(cleaned) > limit:
        fail(f"{label}过长。")
    return cleaned


def parse_paid_at(text: str | None) -> datetime:
    if text is None or not text.strip():
        return datetime.now(SHANGHAI).replace(microsecond=0)
    raw = text.strip()
    if raw.endswith(("z", "Z")):
        raw = raw[:-1] + "+00:00"
    if " " in raw and "T" not in raw:
        raw = raw.replace(" ", "T", 1)
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        fail("付款时间示例：2026-12-01T08:15:00+08:00。没写时区时按北京时间。")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=SHANGHAI)
    return parsed.astimezone(SHANGHAI).replace(microsecond=0)


def fixed_test_voucher() -> Voucher:
    return Voucher(
        amount=DEFAULT_AMOUNT,
        payer=DEFAULT_PAYER,
        paid_at=parse_paid_at(SELF_CHECK_PAID_AT),
        order_no=DEFAULT_ORDER,
        payee=DEFAULT_PAYEE,
        payee_account=DEFAULT_ACCOUNT,
    )


def voucher_from_args(args: argparse.Namespace) -> Voucher:
    return Voucher(
        amount=parse_amount(args.amount),
        payer=parse_plain(args.payer, "付款人", 24),
        paid_at=parse_paid_at(args.paid_at),
        order_no=parse_plain(args.order, "订单号", 40),
        payee=parse_plain(args.payee, "收款方", 24),
        payee_account=parse_plain(args.payee_account, "收款账号", 40),
    )


def static_text() -> str:
    parts = [
        TITLE,
        SUBTITLE,
        AMOUNT_LABEL,
        AMOUNT_NOTE,
        STAMP_TOP,
        STAMP_BOTTOM,
        WATERMARK,
        *FOOTER_LINES,
        *ROW_LABELS,
        "0123456789UTC+-",
    ]
    return "".join(parts)


def load_pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
    except ImportError:
        fail("需要先安装 Pillow：pip install pillow")
    return Image, ImageDraw, ImageFont, PngImagePlugin


def fc_match(family: str) -> str | None:
    try:
        completed = subprocess.run(
            ["fc-match", "-f", "%{file}", family],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    found = completed.stdout.strip()
    if found and Path(found).is_file():
        return found
    return None


def font_indexes(path: str):
    if path.lower().endswith((".ttc", ".otc")):
        yield from range(8)
        return
    yield None


def open_font(image_font, path: str, size: int, index: int | None):
    if index is None:
        return image_font.truetype(path, size=size)
    return image_font.truetype(path, size=size, index=index)


def glyph_signature(font, char: str) -> tuple:
    mask = font.getmask(char)
    width, height = mask.size
    samples = []
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            samples.append(mask.getpixel((x, y)))
    return width, height, tuple(samples)


def font_covers(font, text: str) -> bool:
    try:
        missing = glyph_signature(font, "\ue000")
    except OSError:
        return False
    seen: dict[tuple, str] = {}
    for char in text:
        if char.isspace():
            continue
        try:
            signature = glyph_signature(font, char)
        except OSError:
            return False
        if not any(signature[2]) or signature == missing:
            return False
        if ord(char) > 127:
            previous = seen.get(signature)
            if previous is not None and previous != char:
                return False
            seen[signature] = char
    return True


def find_font(image_font, text: str) -> tuple[str, int | None]:
    seen: set[str] = set()
    candidates: list[str] = []
    for path in FONT_FILES:
        if path not in seen:
            seen.add(path)
            candidates.append(path)
    for family in FONT_FAMILIES:
        found = fc_match(family)
        if found and found not in seen:
            seen.add(found)
            candidates.append(found)
    for path in candidates:
        if not Path(path).is_file():
            continue
        for index in font_indexes(path):
            try:
                probe = open_font(image_font, path, 48, index)
            except OSError:
                continue
            if font_covers(probe, text):
                return path, index
    fail("本机没有能画出这张图的中文字体。")


def font_for_width(image_font, path: str, index: int | None, text: str, max_width: int, start: int, minimum: int):
    size = start
    chosen = open_font(image_font, path, minimum, index)
    while size >= minimum:
        font = open_font(image_font, path, size, index)
        bbox = font.getbbox(text)
        if bbox[2] - bbox[0] <= max_width:
            return font
        chosen = font
        size -= 2
    return chosen


def center_text(draw, box: tuple[int, int, int, int], text: str, font, fill: tuple[int, int, int]):
    left, top, right, bottom = box
    bbox = draw.textbbox((0, 0), text, font=font)
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    x = left + (right - left - width) / 2 - bbox[0]
    y = top + (bottom - top - height) / 2 - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)
    return draw.textbbox((x, y), text, font=font)


def render(image_mod, draw_mod, font_mod, font_path: str, font_index: int | None, voucher: Voucher, currency: str):
    image = image_mod.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = draw_mod.Draw(image)
    draw.rounded_rectangle((32, 28, WIDTH - 32, HEIGHT - 28), radius=22, fill=CARD, outline=LINE, width=2)
    draw.rounded_rectangle((32, 28, WIDTH - 32, 236), radius=22, fill=HEADER)
    draw.rectangle((32, 160, WIDTH - 32, 236), fill=HEADER)
    draw.rectangle((32, 236, WIDTH - 32, 246), fill=ACCENT)

    title_font = open_font(font_mod, font_path, 54, font_index)
    sub_font = open_font(font_mod, font_path, 24, font_index)
    label_font = open_font(font_mod, font_path, 28, font_index)
    note_font = open_font(font_mod, font_path, 24, font_index)
    checks = []

    title_at = (72, 62)
    draw.text(title_at, TITLE, font=title_font, fill=WHITE)
    checks.append((draw.textbbox(title_at, TITLE, font=title_font), WHITE))
    draw.text((72, 146), SUBTITLE, font=sub_font, fill=HEADER_SUB)

    amount_text = f"{currency}{voucher.amount}"
    amount_font = font_for_width(font_mod, font_path, font_index, amount_text, 520, 80, 40)
    draw.text((72, 278), AMOUNT_LABEL, font=note_font, fill=MUTED)
    amount_at = (72, 312)
    draw.text(amount_at, amount_text, font=amount_font, fill=AMOUNT)
    checks.append((draw.textbbox(amount_at, amount_text, font=amount_font), AMOUNT))
    draw.text((72, 430), AMOUNT_NOTE, font=note_font, fill=MUTED)

    stamp_font = open_font(font_mod, font_path, 30, font_index)
    small_stamp = open_font(font_mod, font_path, 20, font_index)
    draw.ellipse((678, 286, 888, 496), outline=STAMP, width=6)
    draw.ellipse((692, 300, 874, 482), outline=STAMP, width=2)
    center_text(draw, (692, 318, 874, 400), STAMP_TOP, stamp_font, STAMP)
    center_text(draw, (692, 392, 874, 468), STAMP_BOTTOM, small_stamp, STAMP)

    row_top = 520
    row_height = 112
    value_font_start = 36
    for label, value in voucher.rows():
        draw.line((72, row_top, WIDTH - 72, row_top), fill=LINE, width=2)
        draw.text((72, row_top + 36), label, font=label_font, fill=MUTED)
        value_font = font_for_width(
            font_mod, font_path, font_index, value, 560, value_font_start, 22
        )
        value_at = (300, row_top + 32)
        draw.text(value_at, value, font=value_font, fill=INK)
        if label == "付款人":
            checks.append((draw.textbbox(value_at, value, font=value_font), INK))
        row_top += row_height
    draw.line((72, row_top, WIDTH - 72, row_top), fill=LINE, width=2)

    footer_top = row_top + 36
    draw.rounded_rectangle((64, footer_top, WIDTH - 64, HEIGHT - 64), radius=16, fill=FOOTER_BG)
    cursor = footer_top + 28
    for line in FOOTER_LINES:
        draw.text((88, cursor), line, font=note_font, fill=INK)
        cursor += 40
    return image, checks


def has_color(image, box: tuple[int, int, int, int], rgb: tuple[int, int, int], tolerance: int) -> bool:
    left, top, right, bottom = (int(v) for v in box)
    if right <= left or bottom <= top:
        return False
    crop = image.crop((left, top, right, bottom))
    pixels = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
    for pixel in pixels:
        if all(abs(channel - goal) <= tolerance for channel, goal in zip(pixel, rgb)):
            return True
    return False


def assert_text(image, checks: list[tuple[tuple, tuple[int, int, int]]], tolerance: int) -> None:
    for box, rgb in checks:
        if not has_color(image, box, rgb, tolerance):
            fail("凭证图上有文字没有画出来。")


def paste_clamped(base, tile, x: int, y: int) -> None:
    if x >= base.size[0] or y >= base.size[1]:
        return
    if x + tile.size[0] <= 0 or y + tile.size[1] <= 0:
        return
    src_left = max(0, -x)
    src_top = max(0, -y)
    dest_x = max(0, x)
    dest_y = max(0, y)
    src_right = min(tile.size[0], base.size[0] - dest_x + src_left)
    src_bottom = min(tile.size[1], base.size[1] - dest_y + src_top)
    piece = tile.crop((src_left, src_top, src_right, src_bottom))
    base.alpha_composite(piece, dest=(dest_x, dest_y))


def add_watermark(image_mod, draw_mod, font_mod, image, font_path: str, font_index: int | None):
    overlay = image_mod.new("RGBA", image.size, (0, 0, 0, 0))
    font = open_font(font_mod, font_path, 52, font_index)
    probe = image_mod.new("RGBA", (1, 1))
    bbox = draw_mod.Draw(probe).textbbox((0, 0), WATERMARK, font=font)
    tile = image_mod.new("RGBA", (bbox[2] - bbox[0] + 48, bbox[3] - bbox[1] + 36), (0, 0, 0, 0))
    draw_mod.Draw(tile).text((24 - bbox[0], 18 - bbox[1]), WATERMARK, font=font, fill=(168, 140, 108, 64))
    resample = image_mod.Resampling.BICUBIC
    rotated = tile.rotate(26, expand=True, resample=resample)
    for x, y in ((240, 640), (80, 860)):
        paste_clamped(overlay, rotated, x, y)
    return image_mod.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def save_png(image, path: Path, png_module) -> None:
    meta = png_module.PngInfo()
    meta.add_text("Software", "qa-agent-team nova test voucher")
    try:
        image.save(path, format="PNG", optimize=True, pnginfo=meta)
    except OSError:
        fail("图片没有写出来。")


def assert_png_file(path: Path, image_mod) -> None:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        fail("写出的文件不是 PNG。")
    with image_mod.open(path) as image:
        image.load()
        if image.format != "PNG" or image.size != (WIDTH, HEIGHT) or image.mode != "RGB":
            fail("写出的 PNG 尺寸不对。")


def prepare_output(text: str, self_check: bool) -> Path:
    if text:
        path = Path(text).expanduser()
    elif self_check:
        path = Path(tempfile.gettempdir()) / "nova-test-voucher-self-check.png"
    else:
        path = Path(tempfile.gettempdir()) / "nova-test-voucher.png"
    if path.suffix.lower() != ".png":
        fail("请指定 .png 文件。")
    resolved = path.resolve()
    if inside_repo(resolved):
        fail("图片不要写进仓库。请改到仓库外的路径。")
    if resolved.exists() and resolved.is_dir():
        fail("输出路径是目录。请指定 .png 文件。")
    if not resolved.parent.is_dir():
        fail("输出目录不存在。")
    return resolved


def currency_mark(image_font, path: str, index: int | None) -> str:
    try:
        font = open_font(image_font, path, 48, index)
    except OSError:
        return "CNY "
    if font_covers(font, "¥"):
        return "¥ "
    return "CNY "


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="生成一张标成测试数据的付款凭证 PNG，供新资金撮合充值页做上传试用。不读取密钥。",
        epilog=(
            "示例：python grokbot/scripts/nova/make_test_voucher.py "
            "--amount 100.00 --payer 测试付款人 "
            "--paid-at 2026-12-01T08:15:00+08:00 --output /tmp/nova-test-voucher.png"
        ),
    )
    parser.add_argument("--amount", default=DEFAULT_AMOUNT, help="金额，最多两位小数。默认 100.00")
    parser.add_argument("--payer", default=DEFAULT_PAYER, help="付款人。默认 测试付款人")
    parser.add_argument(
        "--paid-at",
        dest="paid_at",
        default=None,
        help="付款时间。示例 2026-12-01T08:15:00+08:00。没写时区按北京时间，其他时区会换算成北京时间。默认当前北京时间",
    )
    parser.add_argument("--order", default=DEFAULT_ORDER, help="订单号占位。默认 TEST-ORDER")
    parser.add_argument("--payee", default=DEFAULT_PAYEE, help="收款方占位。默认 测试收款方")
    parser.add_argument(
        "--payee-account",
        dest="payee_account",
        default=DEFAULT_ACCOUNT,
        help="收款账号占位。默认 TEST-PAYEE-PLACEHOLDER",
    )
    parser.add_argument(
        "--output",
        default="",
        help="PNG 路径，必须在仓库外。默认系统临时目录里的 nova-test-voucher.png",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="只用内置测试值生成一张图并检查 PNG。金额、姓名等参数不生效",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    voucher = fixed_test_voucher() if args.self_check else voucher_from_args(args)
    output = prepare_output(args.output, args.self_check)
    image_mod, draw_mod, font_mod, png_module = load_pillow()
    sample = "".join(
        (
            static_text(),
            voucher.amount,
            voucher.paid_at_text(),
            voucher.payer,
            voucher.payee,
            voucher.order_no,
            voucher.payee_account,
        )
    )
    font_path, font_index = find_font(font_mod, sample)
    currency = currency_mark(font_mod, font_path, font_index)
    if not font_covers(open_font(font_mod, font_path, 48, font_index), sample + currency.strip()):
        fail("当前中文字体画不全这张图上的文字。")
    image, checks = render(image_mod, draw_mod, font_mod, font_path, font_index, voucher, currency)
    assert_text(image, checks, tolerance=36)
    marked = add_watermark(image_mod, draw_mod, font_mod, image, font_path, font_index)
    assert_text(marked, checks, tolerance=80)
    save_png(marked, output, png_module)
    assert_png_file(output, image_mod)
    print("ok")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
