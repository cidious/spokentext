"""Sentence-aware commit helpers for live dictation updates."""

from __future__ import annotations

import re
from dataclasses import dataclass

SENTENCE_BOUNDARY_RE = re.compile(r"[.!?](?:[\"'”’)\]]+)?(?=\s|$)")
TRAILING_SENTENCE_PUNCTUATION_RE = re.compile(r"[.!?](?:[\"'”’)\]]+)?$")
WORD_RE = re.compile(r"\w+", flags=re.UNICODE)


@dataclass(slots=True)
class SentenceCommitDecision:
    """Result of processing a live transcription update."""

    commit_text: str = ""
    commit_separator: str = ""
    partial_text: str = ""


def split_completed_sentences(text: str) -> tuple[str, str, str]:
    """Return completed sentence prefix, following whitespace, and trailing remainder."""
    last_match = None
    for match in SENTENCE_BOUNDARY_RE.finditer(text):
        last_match = match

    if last_match is None:
        return "", "", text

    prefix_end = last_match.end()
    prefix = text[:prefix_end].rstrip()
    if not prefix.strip():
        return "", "", text

    remainder = text[prefix_end:]
    separator_match = re.match(r"\s+", remainder)
    separator = separator_match.group(0) if separator_match else ""
    if separator:
        remainder = remainder[len(separator) :]
    return prefix, separator, remainder


def split_after_committed_text(text: str, committed_text: str) -> tuple[str, str]:
    """Return separator and remainder after removing a committed prefix variant."""
    if not committed_text:
        return "", text

    trimmed_committed = committed_text.rstrip()
    prefix_variant = trimmed_committed
    if text.startswith(committed_text):
        prefix_variant = committed_text
    if not text.startswith(prefix_variant):
        prefix_variant = TRAILING_SENTENCE_PUNCTUATION_RE.sub("", trimmed_committed)
        if not prefix_variant or not text.startswith(prefix_variant):
            return "", text

    tail = text[len(prefix_variant) :]
    separator_match = re.match(r"\s+", tail)
    separator = separator_match.group(0) if separator_match else ""
    if separator:
        tail = tail[len(separator) :]
    return separator, tail


def strip_by_word_prefix(full_text: str, committed_prefix: str) -> str | None:
    """Strip a committed prefix using word-level matching when punctuation/case drift."""
    committed_words = [m.group(0).casefold() for m in WORD_RE.finditer(committed_prefix)]
    if not committed_words:
        return None

    full_word_matches = list(WORD_RE.finditer(full_text))
    if not full_word_matches:
        return None

    max_words = min(len(committed_words), len(full_word_matches))
    matched_words = 0
    for idx in range(max_words):
        if full_word_matches[idx].group(0).casefold() != committed_words[idx]:
            break
        matched_words += 1

    required_words = min(10, max(3, int(len(committed_words) * 0.7)))
    if matched_words < required_words:
        return None

    cutoff = full_word_matches[matched_words - 1].end()
    remainder = full_text[cutoff:]
    return re.sub(r"^[\s.!?,:;]+", "", remainder)


class SentenceCommitter:
    """Track stable sentence endings so only completed sentences are finalized early."""

    def __init__(self, stable_partials_required: int = 2) -> None:
        self.stable_partials_required = max(1, stable_partials_required)
        self._committed_prefix = ""
        self._pending_candidate = ""
        self._pending_hits = 0

    @property
    def has_committed_text(self) -> bool:
        """Whether this utterance already committed any text."""
        return bool(self._committed_prefix)

    def reset(self) -> None:
        """Clear utterance-scoped state."""
        self._committed_prefix = ""
        self._pending_candidate = ""
        self._pending_hits = 0

    def process_partial(self, full_text: str) -> SentenceCommitDecision:
        """Commit completed sentence prefixes after they appear stably in live updates."""
        remaining = self.remaining_text(full_text)
        candidate, separator, remainder = split_completed_sentences(remaining)
        if not candidate:
            continued = self._maybe_commit_pending_on_continuation(remaining)
            if continued is not None:
                return continued
            self._pending_candidate = ""
            self._pending_hits = 0
            return SentenceCommitDecision(partial_text=remaining)

        if candidate == self._pending_candidate:
            self._pending_hits += 1
        elif self._pending_candidate and candidate.startswith(self._pending_candidate):
            return self._commit_pending_candidate(remaining)
        else:
            self._pending_candidate = candidate
            self._pending_hits = 1

        if self._pending_hits < self.stable_partials_required:
            return SentenceCommitDecision(partial_text=remaining)

        self._committed_prefix += candidate + separator
        self._pending_candidate = ""
        self._pending_hits = 0
        return SentenceCommitDecision(
            commit_text=candidate,
            commit_separator=separator,
            partial_text=remainder,
        )

    def _maybe_commit_pending_on_continuation(self, remaining: str) -> SentenceCommitDecision | None:
        """Commit a pending sentence if later partials clearly continue beyond it."""
        if not self._pending_candidate:
            return None

        separator, remainder = split_after_committed_text(remaining, self._pending_candidate)
        if not remainder:
            return None
        return self._commit_pending_candidate(remaining, separator=separator, remainder=remainder)

    def _commit_pending_candidate(
        self,
        remaining: str,
        *,
        separator: str | None = None,
        remainder: str | None = None,
    ) -> SentenceCommitDecision:
        """Finalize the current pending sentence and keep the rest live-editable."""
        candidate = self._pending_candidate
        if not candidate:
            return SentenceCommitDecision(partial_text=remaining)

        if separator is None or remainder is None:
            separator, remainder = split_after_committed_text(remaining, candidate)

        resolved_separator = separator if separator is not None else ""
        resolved_remainder = remainder if remainder is not None else ""

        self._committed_prefix += candidate + resolved_separator
        self._pending_candidate = ""
        self._pending_hits = 0
        return SentenceCommitDecision(
            commit_text=candidate,
            commit_separator=resolved_separator,
            partial_text=resolved_remainder,
        )

    def remaining_text(self, full_text: str) -> str:
        """Return only the portion not already sentence-committed in this utterance."""
        if not self._committed_prefix:
            return full_text
        if full_text.startswith(self._committed_prefix):
            return full_text[len(self._committed_prefix) :]

        separator, remainder = split_after_committed_text(full_text, self._committed_prefix)
        if separator or remainder != full_text:
            return remainder

        word_stripped = strip_by_word_prefix(full_text, self._committed_prefix)
        if word_stripped is not None:
            return word_stripped
        return full_text

