"""可选录 HAR。默认参数必须和以前一样，不录。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "browser_defaults",
    ROOT / "tools" / "cloud-computer" / "bin" / "browser_defaults.py",
)
browser_defaults = importlib.util.module_from_spec(SPEC)
sys.modules["browser_defaults"] = browser_defaults
assert SPEC.loader is not None
SPEC.loader.exec_module(browser_defaults)


def test_context_kwargs_does_not_record_unless_asked():
    kwargs = browser_defaults.context_kwargs()
    assert "record_har_path" not in kwargs
    assert "record_har_mode" not in kwargs
    assert kwargs["viewport"] == {"width": 1920, "height": 1200}
    assert browser_defaults.context_kwargs(record_har_path="") == kwargs
    assert browser_defaults.context_kwargs(record_har_path="   ") == kwargs


def test_context_kwargs_records_only_the_requested_har(tmp_path):
    target = tmp_path / "session.har"
    kwargs = browser_defaults.context_kwargs(width=1280, record_har_path=target)
    assert kwargs["record_har_path"] == str(target)
    assert kwargs["record_har_mode"] == "full"
    assert kwargs["record_har_content"] == "embed"
    assert kwargs["viewport"] == {"width": 1280, "height": 1200}
    again = browser_defaults.context_kwargs()
    assert "record_har_path" not in again


def test_record_har_path_must_stay_gitignored():
    try:
        browser_defaults.context_kwargs(record_har_path="session.json")
    except ValueError as exc:
        assert ".har" in str(exc)
    else:
        raise AssertionError("非 .har 路径不应打开录制")
    try:
        browser_defaults.context_kwargs(record_har_path="session.HAR")
    except ValueError:
        pass
    else:
        raise AssertionError("大写扩展名不会被 *.har 忽略")


def test_persistent_context_can_record_without_becoming_the_default(tmp_path, monkeypatch):
    monkeypatch.setattr(browser_defaults, "PROFILE_DIR", tmp_path / "profile")
    plain = browser_defaults.persistent_context_kwargs()
    assert "record_har_path" not in plain
    recorded = browser_defaults.persistent_context_kwargs(record_har_path="session.har")
    assert recorded["record_har_path"] == "session.har"
    assert recorded["headless"] is False
    assert recorded["proxy"] is None
