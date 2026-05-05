# AGENTS.md - SpokenText

Guidelines for AI agents working on this codebase.

## Project Overview

SpokenText is an offline Linux voice dictation tray app. It uses:
- **Python 3.10+** for the application
- **PySide6** for system tray UI and settings dialog
- **faster-whisper** (Whisper `large-v3` by default) for ASR
- **sounddevice** + **numpy** for microphone capture and buffering
- **pynput** for global double-modifier hotkeys
- **pyperclip** for clipboard fallback text injection

### Key Dependencies
- `PySide6` - tray icon, menu, settings window
- `faster-whisper` - transcription engine (`WhisperModel`)
- `sounddevice` - input stream capture
- `numpy` - rolling audio buffers
- `pynput` - global key listener
- `pyperclip` - copy/paste fallback and optional always-copy behavior

## Build & Test Commands

### Python

```bash
# Create and activate virtualenv
python3 -m venv .venv
source .venv/bin/activate

# Install app
pip install -e .

# Install dev extras
pip install -e .[dev]

# Run app
spokentext

# Run tests (project currently uses unittest-style tests)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Optional (if pytest is installed in dev env)
python3 -m pytest -q
```

### Linux text injection helpers

```bash
sudo apt-get install -y xdotool wtype wl-clipboard
```

- X11 typing path: `xdotool`
- Wayland typing path: `wtype`
- Non-ASCII and compatibility fallback: clipboard paste via `pyperclip`

## Code Style Guidelines

### Code patterns used in this repo

- Use module docstrings and concise public method docstrings (see `src/spokentext/*.py`).
- Use type hints on function signatures.
- Data carriers use `@dataclass(slots=True)` (see `src/spokentext/models.py`, `src/spokentext/config.py`, `src/spokentext/hotkeys.py`).
- Keep orchestration in `AppController` and keep component logic in dedicated modules.

### Naming conventions in current code

- **Classes**: `PascalCase` (e.g., `AppController`, `WhisperTranscriber`)
- **Functions/methods**: `snake_case` (e.g., `has_recent_voice_activity`, `update_partial`)
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `HOTKEY_CHOICES`, `MODEL_CHOICES`)

## Runtime/Data Flow Notes

- Entry point: `src/spokentext/main.py` -> creates Qt app and starts `AppController`.
- Recording toggle: hotkey or tray action -> `AppController.toggle_recording()`.
- Live loop behavior (`src/spokentext/app_controller.py`):
  - uses rolling audio snapshots for partial updates,
  - auto-commits stable completed sentences via `src/spokentext/sentence_commit.py` while leaving the trailing fragment live-editable,
  - applies silence segmentation using `silence_timeout_seconds`,
  - commits final text on silence, applies `silence_endpoint_action`, and resets buffer with `AudioRecorder.reset_utterance()`.
- Low vRAM mode (`AppConfig.low_vram_mode`) keeps the ASR model lazy-loaded: `WhisperTranscriber.ensure_loaded()` on recording start and `unload_model()` on stop.
- In low vRAM mode, tray icon switches to yellow while model loading is in progress, then switches to red once recording is active.
- Anti-hallucination filtering lives in `src/spokentext/asr.py` (`AntiHallucinationPolicy`).
- Text replacement is idempotent in `TextInjector.update_partial()` to avoid erase/retype churn in silence.

## Testing Guidelines

- Tests are in `tests/` and currently use `unittest.TestCase` style.
- Existing focused tests:
  - `tests/test_app_controller.py` for silence endpoint and controller lifecycle helper behavior
  - `tests/test_hotkeys.py` for double-modifier detection timing and mapping
  - `tests/test_asr_policy.py` for hallucination filter behavior
  - `tests/test_sentence_commit.py` for stable sentence-end auto-commit behavior
  - `tests/test_config.py` for persisted config defaults/migration behavior
- For modules that rely on desktop/audio runtime (`PySide6`, `sounddevice`, `pynput`), prefer unit-testing pure logic paths and small helpers.

## Project Structure

```
src/spokentext/
├── main.py            # Entry point
├── app_controller.py  # Runtime orchestration (tray/hotkey/record/transcribe/inject)
├── config.py          # JSON config in ~/.config/spokentext/config.json
├── hotkeys.py         # Double-modifier detector + global listener
├── audio.py           # Input stream and rolling buffer utilities
├── asr.py             # faster-whisper wrapper + anti-hallucination policy
├── injection.py       # X11/Wayland typing and clipboard fallback
├── sentence_commit.py # Stable sentence-boundary detection for early commit behavior
├── settings.py        # Settings dialog fields and persistence mapping
├── tray.py            # Tray icon/menu and recording state visuals
└── models.py          # Shared dataclasses for ASR segment/result metadata

tests/
├── test_app_controller.py
├── test_hotkeys.py
├── test_asr_policy.py
├── test_sentence_commit.py
└── test_config.py
```

## Important Rules

- Keep AGENTS guidance aligned to code that exists in this repo; do not add process/tooling instructions that are not present.
- When changing runtime behavior, update both `README.md` and this file if user-facing settings or flow changed (for example, silence timeout behavior).

