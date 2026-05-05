# SpokenText

Offline Linux tray dictation app inspired by Vocalinux and similar UX patterns from macOS tools such as Spokenly/VoiceInk.

## What this starter project includes

- Python tray app (`PySide6`) with icon color state:
  - idle: blue
  - model loading: yellow
  - recording: red
- Global hotkey toggle with double-modifier modes:
  - Double Ctrl/Shift/Alt (any side)
  - Double Left Ctrl/Shift/Alt
  - Double Right Ctrl/Shift/Alt
- Microphone capture and speech-start gating.
- Whisper transcription (`faster-whisper`) starting at `large-v3`.
- Automatic source-language detection (no forced English translation).
- Live partial updates with on-the-fly correction (replaces previous partial text).
- Automatic sentence-end commit for stable `.` / `!` / `?` endings while keeping the current unfinished fragment live-editable.
- Focused text injection for X11/Wayland where supported.
- Clipboard fallback for non-ASCII and compatibility cases.
- Settings window:
  - model size
  - audio input device
  - global hotkey selector
  - silence timeout (default: 1.0 seconds)
  - silence endpoint action: commit-and-continue / commit-and-add-space / commit-and-add-newline
  - low vRAM mode (load ASR model on record start, unload on stop)
  - always copy final transcript to clipboard

See `docs/FEATURE_RESEARCH.md` for product and engine research notes.

## Quick start

```bash
cd /home/cds/dev/spokentext
python -m venv .venv
source .venv/bin/activate
pip install -e .
spokentext
```

## Injection helpers (system packages)

For typing into focused apps, install at least one tool:

```bash
sudo apt-get install -y xdotool wtype wl-clipboard
```

- X11 path uses `xdotool`.
- Wayland path uses `wtype`.
- Clipboard fallback uses `pyperclip` and then paste keystroke.

## Run tests

```bash
cd /home/cds/dev/spokentext
python -m pip install -e .[dev]
python -m pytest -q
```

## Architecture

- `src/spokentext/main.py` - app entrypoint.
- `src/spokentext/app_controller.py` - orchestration/state.
- `src/spokentext/hotkeys.py` - global hotkey detection.
- `src/spokentext/audio.py` - microphone capture.
- `src/spokentext/asr.py` - Whisper + anti-hallucination policy.
- `src/spokentext/injection.py` - text injection routing.
- `src/spokentext/settings.py` - settings dialog.
- `src/spokentext/tray.py` - tray UI.

## Notes

- This is a functional starter, not a finished production app.
- `large-v3` is accurate but heavy; use smaller models on lower-end hardware.
- For production Linux distribution, adding a `whisper.cpp` backend is recommended.

