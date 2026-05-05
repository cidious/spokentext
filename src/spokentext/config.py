"""Configuration persistence for SpokenText."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

APP_DIR = Path.home() / ".config" / "spokentext"
CONFIG_PATH = APP_DIR / "config.json"

HOTKEY_CHOICES: dict[str, str] = {
    "double_ctrl_any": "Double Ctrl (any)",
    "double_shift_any": "Double Shift (any)",
    "double_alt_any": "Double Alt (any)",
    "double_ctrl_left": "Double Left Ctrl",
    "double_shift_left": "Double Left Shift",
    "double_alt_left": "Double Left Alt",
    "double_ctrl_right": "Double Right Ctrl",
    "double_shift_right": "Double Right Shift",
    "double_alt_right": "Double Right Alt",
}

SILENCE_ENDPOINT_ACTION_CHOICES: dict[str, str] = {
    "commit-and-continue": "Commit and continue",
    "commit-and-add-space": "Commit and add space",
    "commit-and-add-newline": "Commit and add newline",
}

MODEL_CHOICES = ["tiny", "base", "small", "medium", "large-v3"]


@dataclass(slots=True)
class AppConfig:
    """App settings persisted as JSON."""

    model_size: str = "large-v3"
    audio_device_name: str = "default"
    hotkey_mode: str = "double_ctrl_any"
    always_copy_to_clipboard: bool = False
    language: str = "auto"
    speech_rms_threshold: float = 0.012
    silence_timeout_seconds: float = 1.0
    silence_endpoint_action: str = "commit-and-continue"
    low_vram_mode: bool = False

    @classmethod
    def load(cls) -> "AppConfig":
        """Load config or create defaults when missing/invalid."""
        if not CONFIG_PATH.exists():
            config = cls()
            config.save()
            return config

        try:
            payload = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            config = cls()
            config.save()
            return config

        defaults = asdict(cls())
        normalized = {**defaults, **{k: v for k, v in payload.items() if k in defaults}}
        if "silence_timeout_seconds" not in payload and "silence_timeout" in payload:
            normalized["silence_timeout_seconds"] = payload["silence_timeout"]
        # Migrate legacy default that forced English and caused translation-like output.
        if normalized.get("language") == "en":
            normalized["language"] = "auto"
        if normalized.get("silence_endpoint_action") not in SILENCE_ENDPOINT_ACTION_CHOICES:
            normalized["silence_endpoint_action"] = "commit-and-continue"
        config = cls(**normalized)
        config.save()
        return config

    def save(self) -> None:
        """Write configuration atomically enough for local desktop use."""
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

