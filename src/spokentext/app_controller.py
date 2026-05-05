"""Main application orchestration."""

from __future__ import annotations

import threading
import time

from PySide6.QtWidgets import QApplication

from spokentext.asr import WhisperTranscriber
from spokentext.audio import AudioRecorder
from spokentext.config import AppConfig
from spokentext.hotkeys import GlobalHotkeyListener
from spokentext.injection import TextInjector
from spokentext.sentence_commit import SentenceCommitDecision, SentenceCommitter
from spokentext.settings import SettingsDialog
from spokentext.tray import TrayController


def endpoint_suffix_for_action(action: str) -> str:
    """Map configured silence endpoint action to text appended after commit."""
    mapping = {
        "commit-and-continue": "",
        "commit-and-add-space": " ",
        "commit-and-add-newline": "\n",
    }
    return mapping.get(action, "")


class AppController:
    """Wire hotkeys, recording, ASR, injection, and settings together."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.config = AppConfig.load()

        self.tray = TrayController()
        self.tray.start_stop_requested.connect(self.toggle_recording)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.quit_requested.connect(self.shutdown)

        self.hotkeys = GlobalHotkeyListener(self.config.hotkey_mode, self.toggle_recording)
        self.recorder = AudioRecorder(rms_threshold=self.config.speech_rms_threshold)
        self.injector = TextInjector(always_copy_to_clipboard=self.config.always_copy_to_clipboard)
        self.transcriber = WhisperTranscriber(
            model_size=self.config.model_size,
            language=self.config.language,
            lazy_load=self.config.low_vram_mode,
        )
        self.sentence_committer = SentenceCommitter()

        self._is_recording = False
        self._worker: threading.Thread | None = None
        self._stop_worker = threading.Event()
        self._silence_suffix_already_inserted = False

    def start(self) -> None:
        """Start tray + hotkey listener."""
        self.tray.show()
        self.hotkeys.start()

    def toggle_recording(self) -> None:
        """Start or stop a dictation session."""
        if self._is_recording:
            self._stop_recording()
            return
        try:
            self._start_recording()
        except Exception as exc:
            self._is_recording = False
            self.tray.set_recording(False)
            self.tray.tray.showMessage("SpokenText", f"Failed to start recording: {exc}")

    def _start_recording(self) -> None:
        self._is_recording = True
        self._prepare_transcriber_for_recording()
        self.sentence_committer.reset()
        self._silence_suffix_already_inserted = False
        self.injector.begin_session()
        self.tray.set_recording(True)
        self.recorder.start(device_name=self.config.audio_device_name)
        self._stop_worker.clear()
        self._worker = threading.Thread(target=self._stream_loop, daemon=True)
        self._worker.start()

    def _stop_recording(self) -> None:
        self._is_recording = False
        self._stop_worker.set()
        self.tray.set_recording(False)
        audio = self.recorder.stop()
        try:
            if self.recorder.speech_started and audio.size > int(0.35 * self.recorder.sample_rate):
                final = self.transcriber.transcribe(audio, sample_rate=self.recorder.sample_rate).text
                remainder = self.sentence_committer.remaining_text(final)
                if remainder:
                    self.injector.commit(remainder)
                    self._silence_suffix_already_inserted = False
            self.sentence_committer.reset()
            self._silence_suffix_already_inserted = False
        finally:
            self._cleanup_transcriber_after_recording()

    def _prepare_transcriber_for_recording(self) -> None:
        """Ensure ASR model is loaded for an active recording session."""
        show_loading = self.config.low_vram_mode and not self.transcriber.is_loaded
        if show_loading:
            self.tray.set_loading(True)
        try:
            self.transcriber.ensure_loaded()
        finally:
            if show_loading:
                self.tray.set_loading(False)

    def _cleanup_transcriber_after_recording(self) -> None:
        """Release ASR model after recording when low-vRAM mode is enabled."""
        if self.config.low_vram_mode:
            self.transcriber.unload_model()

    def _stream_loop(self) -> None:
        """Continuously update partial transcript once speech begins."""
        min_partial_samples = int(0.6 * self.recorder.sample_rate)
        min_commit_samples = int(0.35 * self.recorder.sample_rate)
        partial_interval_seconds = 0.45
        loop_sleep_seconds = 0.08
        last_partial_transcribe = 0.0
        while not self._stop_worker.is_set():
            if not self.recorder.speech_started:
                time.sleep(loop_sleep_seconds)
                continue

            timeout = float(self.config.silence_timeout_seconds)
            if not self.recorder.has_recent_voice_activity(timeout):
                audio = self.recorder.snapshot()
                committed_any = self.sentence_committer.has_committed_text
                if audio.size >= min_commit_samples:
                    final_text = self.transcriber.transcribe(audio, sample_rate=self.recorder.sample_rate).text
                    remainder = self.sentence_committer.remaining_text(final_text)
                    if remainder:
                        self.injector.commit(remainder)
                        committed_any = True
                        self._silence_suffix_already_inserted = False
                self._append_configured_silence_suffix(committed_any)
                self.recorder.reset_utterance()
                self.sentence_committer.reset()
                self._silence_suffix_already_inserted = False
                last_partial_transcribe = 0.0
                time.sleep(loop_sleep_seconds)
                continue

            now = time.monotonic()
            if (now - last_partial_transcribe) < partial_interval_seconds:
                time.sleep(loop_sleep_seconds)
                continue

            audio = self.recorder.snapshot()
            if audio.size < min_partial_samples:
                time.sleep(loop_sleep_seconds)
                continue
            text = self.transcriber.transcribe(audio, sample_rate=self.recorder.sample_rate).text
            last_partial_transcribe = now
            if text:
                decision = self.sentence_committer.process_partial(text)
                self._apply_sentence_commit_decision(decision)
            time.sleep(loop_sleep_seconds)

    def _apply_sentence_commit_decision(self, decision: SentenceCommitDecision) -> None:
        """Apply live sentence commit actions while preserving endpoint suffix behavior."""
        if decision.commit_text:
            self.injector.commit(decision.commit_text)
            if decision.commit_separator:
                self.injector.append_text(decision.commit_separator)
                self._silence_suffix_already_inserted = False
            elif not decision.partial_text and self.config.silence_endpoint_action == "commit-and-add-space":
                self.injector.append_text(" ")
                self._silence_suffix_already_inserted = True
            else:
                self._silence_suffix_already_inserted = False

        if decision.partial_text:
            self._silence_suffix_already_inserted = False
            self.injector.update_partial(decision.partial_text)

    def _append_configured_silence_suffix(self, committed_any: bool) -> None:
        """Append the configured silence endpoint suffix unless it was already emitted."""
        if not committed_any or self._silence_suffix_already_inserted:
            return

        suffix = endpoint_suffix_for_action(self.config.silence_endpoint_action)
        if suffix:
            self.injector.append_text(suffix)

    def open_settings(self) -> None:
        """Show settings dialog and restart components that depend on config."""
        dialog = SettingsDialog(config=self.config)
        if not dialog.exec():
            return

        new_config = dialog.updated_config()
        new_config.save()

        hotkey_changed = new_config.hotkey_mode != self.config.hotkey_mode
        model_changed = new_config.model_size != self.config.model_size
        low_vram_changed = new_config.low_vram_mode != self.config.low_vram_mode

        self.config = new_config
        self.injector.always_copy_to_clipboard = self.config.always_copy_to_clipboard

        if hotkey_changed:
            self.hotkeys.stop()
            self.hotkeys = GlobalHotkeyListener(self.config.hotkey_mode, self.toggle_recording)
            self.hotkeys.start()

        if model_changed or low_vram_changed:
            self.transcriber.unload_model()
            self.transcriber = WhisperTranscriber(
                model_size=self.config.model_size,
                language=self.config.language,
                lazy_load=self.config.low_vram_mode,
            )

    def shutdown(self) -> None:
        """Best-effort graceful shutdown."""
        if self._is_recording:
            self._stop_recording()
        self.transcriber.unload_model()
        self.hotkeys.stop()
        self.tray.tray.hide()
        self.app.quit()

