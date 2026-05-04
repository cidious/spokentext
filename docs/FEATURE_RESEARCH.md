# Feature Research: Vocalinux, Spokenly, VoiceInk (macOS)

Date: 2026-05-04

This is a practical feature snapshot based on public descriptions and typical product behavior for these tools.
It is intended to guide architecture decisions for this project.

## Common Product Pattern

- Tray/menu bar app with a global hotkey to toggle dictation.
- Offline or mostly-offline ASR path preferred for privacy.
- Immediate transcription to currently focused text field.
- Keyboard-first workflow with optional settings panel.
- Lightweight feedback while recording (icon color/status + optional sound).

## Vocalinux (Linux)

- Strong Linux-first focus: X11 + Wayland support.
- Multiple engines: `whisper.cpp`, OpenAI Whisper, VOSK.
- Toggle/push-to-talk activation via global shortcuts.
- System tray integration and desktop autostart support.
- Emphasis on privacy and fully offline operation.
- Recent improvements: non-ASCII injection fallback through clipboard, better Wayland/IBus behavior.

## Spokenly / VoiceInk Style (macOS)

- Global hotkey launches short dictation sessions into any app.
- Fast UX: start speaking quickly, minimal mode switching.
- Menu bar status feedback while recording/transcribing.
- Strong correction behavior where partial transcripts are refined as more audio arrives.
- Clipboard fallback used for compatibility in apps that block direct key injection.

## Engine Choice Research

## Candidate: `whisper.cpp`

Pros:
- Best Linux packaging story for offline desktop apps.
- Works broadly on CPU and can use Vulkan across AMD/Intel/NVIDIA.
- Lower runtime footprint than full Python/PyTorch stacks.
- Easy deployment with pre-quantized GGUF models.

Cons:
- Python ecosystem wrappers for true streaming + rich segment metadata are less uniform.
- Top-end large model quality can trail optimized CTranslate2 pipelines in some setups.

## Candidate: `faster-whisper` (CTranslate2)

Pros:
- Very strong accuracy/latency balance in Python.
- Good support for `large-v3` and VAD filtering.
- Rich segment metadata helps anti-hallucination policy.

Cons:
- Heavier dependency chain than bare `whisper.cpp` CLI route.
- GPU acceleration story depends on local CUDA/OpenCL setup and may vary by distro.

## Recommendation

- **Default product recommendation for Linux distribution**: `whisper.cpp` for easiest broad offline deployment.
- **Current implementation in this starter project**: `faster-whisper` with `large-v3` to satisfy strong quality + metadata needs quickly.
- **Planned next step**: add a `whisper.cpp` backend option behind the same `Transcriber` interface.

## Anti-Hallucination Tactics

- VAD-gated decoding so silent audio is skipped.
- `condition_on_previous_text=False` to avoid runaway context carryover.
- Greedy/low-temperature decode (`beam_size=1`, `temperature=0.0`).
- Segment-level filtering by `avg_logprob`, `no_speech_prob`, `compression_ratio`.
- Repetition/punctuation cleanup and conservative commit rules.
- Only start live updates after speech energy threshold is crossed.

## Product Decisions for This Project

- Tray icon blue when idle, red when recording.
- Global hotkey: double modifier with side-specific modes.
- Start recording on trigger, stop on trigger.
- Live partial text updates while recording; replace previous partial text on each refresh.
- Settings: model size, input device, hotkey mode, always-copy-to-clipboard checkbox.

