"""Focused text injection backends for X11 and Wayland."""

from __future__ import annotations

import os
import shutil
import subprocess

import pyperclip


def _has_cmd(name: str) -> bool:
    return shutil.which(name) is not None


class TextInjector:
    """Inject text into current focused input with clipboard fallback."""

    def __init__(self, always_copy_to_clipboard: bool = False) -> None:
        self.always_copy_to_clipboard = always_copy_to_clipboard
        self._last_partial = ""

    def begin_session(self) -> None:
        """Reset per-recording partial text state."""
        self._last_partial = ""

    def update_partial(self, new_text: str) -> None:
        """Replace previously inserted partial with improved text."""
        new_text = new_text.strip()
        if not new_text:
            return
        if new_text == self._last_partial:
            return
        self._delete_chars(len(self._last_partial))
        self._type_text(new_text)
        self._last_partial = new_text

    def commit(self, final_text: str) -> None:
        """Finalize current composition and optionally keep clipboard updated."""
        final_text = final_text.strip()
        if not final_text:
            self._last_partial = ""
            return
        self.update_partial(final_text)
        if self.always_copy_to_clipboard:
            pyperclip.copy(final_text)
        self._last_partial = ""

    def append_text(self, text: str) -> None:
        """Append extra text without touching partial replacement state."""
        if not text:
            return
        if text == " ":
            self._press_key("space")
            return
        if text == "\n":
            self._press_key("Return")
            return
        self._type_text(text)

    def _press_key(self, key_name: str) -> None:
        """Press a single key in the focused input target."""
        session = self._session_type()
        if session == "x11" and _has_cmd("xdotool"):
            subprocess.run(["xdotool", "key", key_name], check=False)
            return
        if session == "wayland" and _has_cmd("wtype"):
            subprocess.run(["wtype", "-k", key_name], check=False)
            return

        fallback = " " if key_name.lower() == "space" else "\n"
        self._type_text(fallback)

    def _session_type(self) -> str:
        if os.getenv("WAYLAND_DISPLAY"):
            return "wayland"
        return "x11"

    def _delete_chars(self, count: int) -> None:
        if count <= 0:
            return

        session = self._session_type()
        if session == "x11" and _has_cmd("xdotool"):
            subprocess.run(["xdotool", "key", "--repeat", str(count), "BackSpace"], check=False)
            return

        if session == "wayland" and _has_cmd("wtype"):
            for _ in range(count):
                subprocess.run(["wtype", "-k", "BackSpace"], check=False)
            return

    def _type_text(self, text: str) -> None:
        if any(ord(ch) > 127 for ch in text):
            self._paste_via_clipboard(text)
            return

        session = self._session_type()
        if session == "x11" and _has_cmd("xdotool"):
            subprocess.run(["xdotool", "type", "--clearmodifiers", text], check=False)
            return

        if session == "wayland" and _has_cmd("wtype"):
            subprocess.run(["wtype", text], check=False)
            return

        self._paste_via_clipboard(text)

    def _paste_via_clipboard(self, text: str) -> None:
        pyperclip.copy(text)
        session = self._session_type()

        if session == "x11" and _has_cmd("xdotool"):
            subprocess.run(["xdotool", "key", "ctrl+v"], check=False)
            return
        if session == "wayland" and _has_cmd("wtype"):
            subprocess.run(["wtype", "-M", "ctrl", "v", "-m", "ctrl"], check=False)

