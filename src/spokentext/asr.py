"""Whisper transcription and anti-hallucination policy."""

from __future__ import annotations

import gc
import re
from dataclasses import dataclass

import numpy as np

from spokentext.models import ASRResult, SegmentMeta


def _resample_audio(audio: np.ndarray, input_rate: int, output_rate: int = 16_000) -> np.ndarray:
    """Resample mono audio with linear interpolation for Whisper input."""
    if audio.size == 0 or input_rate == output_rate:
        return audio.astype(np.float32, copy=False)

    duration_seconds = audio.size / float(input_rate)
    if duration_seconds <= 0:
        return np.zeros(0, dtype=np.float32)

    output_samples = max(1, int(round(duration_seconds * output_rate)))
    old_x = np.linspace(0.0, duration_seconds, num=audio.size, endpoint=False)
    new_x = np.linspace(0.0, duration_seconds, num=output_samples, endpoint=False)
    return np.interp(new_x, old_x, audio).astype(np.float32, copy=False)


@dataclass(slots=True)
class AntiHallucinationPolicy:
    """Apply conservative rules so only spoken text is emitted."""

    min_avg_logprob: float = -1.0
    max_no_speech_prob: float = 0.55
    max_compression_ratio: float = 2.3

    def accept_segment(self, segment: SegmentMeta) -> bool:
        """Keep only likely spoken segments based on confidence and metadata."""
        if not segment.text.strip():
            return False
        if segment.avg_logprob is not None and segment.avg_logprob < self.min_avg_logprob:
            return False
        if segment.no_speech_prob is not None and segment.no_speech_prob > self.max_no_speech_prob:
            return False
        if segment.compression_ratio is not None and segment.compression_ratio > self.max_compression_ratio:
            return False
        return True

    def normalize_text(self, text: str) -> str:
        """Trim artifacts and repeated punctuation often produced by hallucinations."""
        cleaned = re.sub(r"\s+", " ", text).strip()
        cleaned = re.sub(r"([!?.,])\1{2,}", r"\1", cleaned)
        cleaned = re.sub(r"\b(\w+)(\s+\1){3,}\b", r"\1", cleaned, flags=re.IGNORECASE)
        return cleaned

    def filter_result(self, result: ASRResult) -> ASRResult:
        """Filter segments and return cleaned aggregate text."""
        kept = [segment for segment in result.segments if self.accept_segment(segment)]
        text = " ".join(segment.text.strip() for segment in kept)
        return ASRResult(text=self.normalize_text(text), segments=kept)


class WhisperTranscriber:
    """Thin wrapper around faster-whisper with strict decode settings."""

    def __init__(
        self,
        model_size: str = "large-v3",
        language: str | None = "auto",
        lazy_load: bool = False,
    ) -> None:
        self.model_size = model_size
        self.language = language or "auto"
        self.lazy_load = lazy_load
        self.policy = AntiHallucinationPolicy()
        self._model = None
        if not self.lazy_load:
            self.ensure_loaded()

    @property
    def is_loaded(self) -> bool:
        """Whether a Whisper model instance is currently in memory."""
        return self._model is not None

    def ensure_loaded(self) -> None:
        """Load the model when missing."""
        if self._model is not None:
            return
        from faster_whisper import WhisperModel

        self._model = WhisperModel(self.model_size, device="auto", compute_type="auto")

    def unload_model(self) -> None:
        """Drop model reference so GPU/CPU memory can be reclaimed."""
        if self._model is None:
            return
        self._model = None
        gc.collect()

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16_000) -> ASRResult:
        """Transcribe mono float32 audio and return filtered text."""
        if audio.size == 0:
            return ASRResult(text="", segments=[])

        self.ensure_loaded()
        audio = _resample_audio(audio, input_rate=sample_rate, output_rate=16_000)
        model = self._model
        if model is None:
            return ASRResult(text="", segments=[])

        language = None if self.language == "auto" else self.language
        segments, _info = model.transcribe(
            audio,
            language=language,
            task="transcribe",
            beam_size=1,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            vad_filter=True,
            no_speech_threshold=0.6,
            compression_ratio_threshold=2.2,
            log_prob_threshold=-1.2,
            initial_prompt="Transcribe only spoken words that are audible.",
        )

        all_segments: list[SegmentMeta] = []
        for segment in segments:
            all_segments.append(
                SegmentMeta(
                    text=segment.text,
                    avg_logprob=getattr(segment, "avg_logprob", None),
                    no_speech_prob=getattr(segment, "no_speech_prob", None),
                    compression_ratio=getattr(segment, "compression_ratio", None),
                )
            )

        result = ASRResult(text=" ".join(segment.text for segment in all_segments), segments=all_segments)
        return self.policy.filter_result(result)

