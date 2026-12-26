"""本次 Windows 开机内的后台暂停状态。"""

from __future__ import annotations

import os
import subprocess
from functools import lru_cache

from .config import PAUSE_BOOT_FILE
from .storage import AutoBoyaStore


@lru_cache(maxsize=1)
def current_boot_id() -> str:
    if os.name != "nt":
        raise OSError("本次开机暂停仅支持 Windows")
    # 快速启动会保留内核会话，系统启动时间可能不变；开机事件每次启动都会更新。
    command = ("$event=Get-WinEvent -FilterHashtable "
               "@{LogName='System';ProviderName='Microsoft-Windows-Kernel-General';Id=12} "
               "-MaxEvents 1 -ErrorAction Stop; "
               "'{0}:{1}' -f $event.RecordId,$event.TimeCreated.ToUniversalTime().Ticks")
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True, text=True, timeout=15, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    boot_id = result.stdout.strip()
    parts = boot_id.split(":")
    if len(parts) != 2 or any(not part.isdecimal() for part in parts):
        raise RuntimeError("无法确定本次 Windows 开机事件")
    return boot_id


def is_paused_for_boot(store: AutoBoyaStore) -> bool:
    if not store.path(PAUSE_BOOT_FILE).exists():
        return False
    try:
        marker = store.load_json(PAUSE_BOOT_FILE)
        # 标记损坏或无法核对开机时间时，保守停止，避免意外恢复轮询。
        return not isinstance(marker, dict) or not isinstance(marker.get("boot_id"), str) or marker["boot_id"] == current_boot_id()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return True


def pause_for_boot(store: AutoBoyaStore) -> None:
    boot_id = current_boot_id()
    store.init()
    store.save_json(PAUSE_BOOT_FILE, {"boot_id": boot_id})
