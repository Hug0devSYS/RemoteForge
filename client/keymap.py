from __future__ import annotations

import tkinter as tk

KEYSYM_TO_CODE = {
    "BackSpace": "Backspace",
    "Tab": "Tab",
    "Return": "Enter",
    "Shift_L": "ShiftLeft",
    "Shift_R": "ShiftRight",
    "Control_L": "ControlLeft",
    "Control_R": "ControlRight",
    "Alt_L": "AltLeft",
    "Alt_R": "AltRight",
    "Pause": "Pause",
    "Caps_Lock": "CapsLock",
    "Escape": "Escape",
    "space": "Space",
    "Prior": "PageUp",
    "Next": "PageDown",
    "End": "End",
    "Home": "Home",
    "Left": "ArrowLeft",
    "Up": "ArrowUp",
    "Right": "ArrowRight",
    "Down": "ArrowDown",
    "Insert": "Insert",
    "Delete": "Delete",
    "Num_Lock": "NumLock",
    "Scroll_Lock": "ScrollLock",
}
for index in range(1, 13):
    KEYSYM_TO_CODE[f"F{index}"] = f"F{index}"


def browser_key_code(event: tk.Event) -> str | None:
    keysym = str(event.keysym)
    if len(keysym) == 1 and keysym.isalpha():
        return f"Key{keysym.upper()}"
    if len(keysym) == 1 and keysym.isdigit():
        return f"Digit{keysym}"
    return KEYSYM_TO_CODE.get(keysym)
