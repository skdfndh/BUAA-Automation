from __future__ import annotations

from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from autoboya import boot_pause, cli, td
from autoboya.config import PAUSE_BOOT_FILE, STOP_FILE
from autoboya.scheduler import AutomationRunner
from autoboya.storage import AutoBoyaStore


def test_pause_applies_only_to_current_boot(monkeypatch, tmp_path):
    store = AutoBoyaStore(tmp_path)
    monkeypatch.setattr(boot_pause, "current_boot_id", lambda: "100:1000")
    boot_pause.pause_for_boot(store)
    assert boot_pause.is_paused_for_boot(store)
    monkeypatch.setattr(boot_pause, "current_boot_id", lambda: "101:2000")
    assert not boot_pause.is_paused_for_boot(store)


def test_unreadable_pause_marker_stops_safely(tmp_path):
    store = AutoBoyaStore(tmp_path)
    store.path(PAUSE_BOOT_FILE).parent.mkdir(parents=True)
    store.path(PAUSE_BOOT_FILE).write_text("{", encoding="utf-8")
    assert boot_pause.is_paused_for_boot(store)


def test_paused_worker_does_not_run_or_start_td(monkeypatch, tmp_path):
    store = AutoBoyaStore(tmp_path)
    monkeypatch.setattr(boot_pause, "current_boot_id", lambda: "100:1000")
    boot_pause.pause_for_boot(store)
    store.save_json("settings.json", {"td_enabled": True})
    AutomationRunner(store).run_forever()
    assert not store.path("run/autoboya.pid").exists()
    with pytest.raises(RuntimeError, match="本次开机已暂停"):
        cli.start_background_worker(store)
    popen = Mock()
    monkeypatch.setattr(td.subprocess, "Popen", popen)
    td.ensure_td_worker(store)
    popen.assert_not_called()


def test_pause_command_requests_stop_without_changing_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTOBOYA_HOME", str(tmp_path))
    monkeypatch.setattr(boot_pause, "current_boot_id", lambda: "100:1000")
    monkeypatch.setattr("autoboya.status.worker_running", lambda store: False)
    monkeypatch.setattr(td, "td_running", lambda store: False)
    store = AutoBoyaStore(tmp_path)
    store.init()
    settings = {"td_enabled": False, "class_signin_enabled": True}
    store.save_json("settings.json", settings)
    result = CliRunner().invoke(cli.app, ["pause-this-boot"])
    assert result.exit_code == 0, result.output
    assert store.path(STOP_FILE).exists()
    assert boot_pause.is_paused_for_boot(store)
    assert store.load_json("settings.json") == settings
