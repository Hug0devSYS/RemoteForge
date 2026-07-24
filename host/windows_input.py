"""Restricted Windows input injection for authorized RemoteForge sessions."""

from __future__ import annotations

import ctypes
import platform
from typing import Any

IS_WINDOWS = platform.system() == "Windows"

if IS_WINDOWS:
    USER32 = ctypes.windll.user32

MOUSE_FLAGS = {
    ("left", "down"): 0x0002,
    ("left", "up"): 0x0004,
    ("right", "down"): 0x0008,
    ("right", "up"): 0x0010,
    ("middle", "down"): 0x0020,
    ("middle", "up"): 0x0040,
}

SPECIAL_KEYS = {
    "Backspace": 0x08,
    "Tab": 0x09,
    "Enter": 0x0D,
    "ShiftLeft": 0x10,
    "ShiftRight": 0x10,
    "ControlLeft": 0x11,
    "ControlRight": 0x11,
    "AltLeft": 0x12,
    "AltRight": 0x12,
    "Pause": 0x13,
    "CapsLock": 0x14,
    "Escape": 0x1B,
    "Space": 0x20,
    "PageUp": 0x21,
    "PageDown": 0x22,
    "End": 0x23,
    "Home": 0x24,
    "ArrowLeft": 0x25,
    "ArrowUp": 0x26,
    "ArrowRight": 0x27,
    "ArrowDown": 0x28,
    "Insert": 0x2D,
    "Delete": 0x2E,
    "NumLock": 0x90,
    "ScrollLock": 0x91,
}
for index in range(1, 13):
    SPECIAL_KEYS[f"F{index}"] = 0x6F + index


def virtual_key(code: str) -> int | None:
    if code.startswith("Key") and len(code) == 4 and code[3].isalpha():
        return ord(code[3].upper())
    if code.startswith("Digit") and len(code) == 6 and code[5].isdigit():
        return ord(code[5])
    return SPECIAL_KEYS.get(code)


def apply_event(payload: dict[str, Any]) -> bool:
    if not IS_WINDOWS:
        return False

    event_type = payload.get("type")
    if event_type == "mouse_move":
        width = USER32.GetSystemMetrics(0)
        height = USER32.GetSystemMetrics(1)
        x = int(float(payload["x"]) * max(1, width - 1))
        y = int(float(payload["y"]) * max(1, height - 1))
        USER32.SetCursorPos(x, y)
        return True

    if event_type == "mouse_button":
        flag = MOUSE_FLAGS.get((payload.get("button"), payload.get("action")))
        if flag is None:
            return False
        USER32.mouse_event(flag, 0, 0, 0, 0)
        return True

    if event_type == "wheel":
        USER32.mouse_event(0x0800, 0, 0, int(payload.get("delta", 0)) * 120, 0)
        return True

    if event_type in {"key_down", "key_up"}:
        vk = virtual_key(str(payload.get("code", "")))
        if vk is None:
            return False
        flags = 0x0002 if event_type == "key_up" else 0
        USER32.keybd_event(vk, 0, flags, 0)
        return True

    return False
