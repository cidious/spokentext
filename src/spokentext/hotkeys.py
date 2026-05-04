"""Global double-modifier hotkey detection."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

try:
    from pynput import keyboard
except ImportError:  # pragma: no cover - handled at runtime in GUI app
    keyboard = None


@dataclass(slots=True)
class HotkeyEvent:
    """Simple normalized key event for detector tests and runtime."""

    key_name: str
    pressed_at: float


class DoubleModifierDetector:
    """Detect double-press of a configured modifier within a short window."""

    def __init__(self, mode: str, window_seconds: float = 0.45) -> None:
        self.mode = mode
        self.window_seconds = window_seconds
        self._last_tap = 0.0

    def feed(self, event: HotkeyEvent) -> bool:
        """Return True when the second matching tap is seen in time."""
        if not self.matches(event.key_name):
            return False
        if event.pressed_at - self._last_tap <= self.window_seconds:
            self._last_tap = 0.0
            return True
        self._last_tap = event.pressed_at
        return False

    def matches(self, key_name: str) -> bool:
        """Check whether a key name matches configured side + modifier."""
        mapping = {
            "double_ctrl_any": {"ctrl", "ctrl_l", "ctrl_r"},
            "double_shift_any": {"shift", "shift_l", "shift_r"},
            "double_alt_any": {"alt", "alt_l", "alt_r"},
            "double_ctrl_left": {"ctrl_l"},
            "double_shift_left": {"shift_l"},
            "double_alt_left": {"alt_l"},
            "double_ctrl_right": {"ctrl_r"},
            "double_shift_right": {"shift_r"},
            "double_alt_right": {"alt_r"},
        }
        allowed = mapping.get(self.mode, {"ctrl", "ctrl_l", "ctrl_r"})
        return key_name in allowed


class GlobalHotkeyListener:
    """Threaded global keyboard listener that calls back on hotkey trigger."""

    def __init__(self, mode: str, on_trigger: Callable[[], None]) -> None:
        self.detector = DoubleModifierDetector(mode=mode)
        self.on_trigger = on_trigger
        self._listener = None
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start pynput listener if dependency is available."""
        if keyboard is None:
            raise RuntimeError("pynput is required for global hotkeys")

        def on_press(key: object) -> None:
            key_name = self._normalize_key_name(key)
            if not key_name:
                return
            event = HotkeyEvent(key_name=key_name, pressed_at=time.monotonic())
            if self.detector.feed(event):
                self.on_trigger()

        with self._lock:
            self._listener = keyboard.Listener(on_press=on_press)
            self._listener.daemon = True
            self._listener.start()

    def stop(self) -> None:
        """Stop listener thread."""
        with self._lock:
            if self._listener is not None:
                self._listener.stop()
                self._listener = None

    @staticmethod
    def _normalize_key_name(key: object) -> str | None:
        text = str(key)
        mapping = {
            "Key.ctrl": "ctrl",
            "Key.ctrl_l": "ctrl_l",
            "Key.ctrl_r": "ctrl_r",
            "Key.shift": "shift",
            "Key.shift_l": "shift_l",
            "Key.shift_r": "shift_r",
            "Key.alt": "alt",
            "Key.alt_l": "alt_l",
            "Key.alt_r": "alt_r",
            "Key.alt_gr": "alt_r",
        }
        return mapping.get(text)

