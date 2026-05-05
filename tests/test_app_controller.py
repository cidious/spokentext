import unittest
from types import SimpleNamespace

from spokentext.app_controller import AppController
from spokentext.sentence_commit import SentenceCommitDecision


class _FakeInjector:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def commit(self, text: str) -> None:
        self.calls.append(("commit", text))

    def append_text(self, text: str) -> None:
        self.calls.append(("append", text))

    def update_partial(self, text: str) -> None:
        self.calls.append(("partial", text))


class _FakeTranscriber:
    def __init__(self) -> None:
        self.ensure_loaded_calls = 0
        self.unload_calls = 0
        self.is_loaded = False

    def ensure_loaded(self) -> None:
        self.ensure_loaded_calls += 1
        self.is_loaded = True

    def unload_model(self) -> None:
        self.unload_calls += 1


class _FakeTray:
    def __init__(self) -> None:
        self.loading_calls: list[bool] = []

    def set_loading(self, is_loading: bool) -> None:
        self.loading_calls.append(is_loading)


class AppControllerSentenceEndpointTests(unittest.TestCase):
    def _make_controller(
        self,
        silence_endpoint_action: str = "commit-and-add-space",
        low_vram_mode: bool = False,
    ) -> AppController:
        controller = object.__new__(AppController)
        controller.config = SimpleNamespace(
            silence_endpoint_action=silence_endpoint_action,
            low_vram_mode=low_vram_mode,
        )
        controller.injector = _FakeInjector()
        controller.transcriber = _FakeTranscriber()
        controller.tray = _FakeTray()
        controller._silence_suffix_already_inserted = False
        return controller

    def test_sentence_commit_eagerly_appends_space_for_add_space_mode(self) -> None:
        controller = self._make_controller()

        controller._apply_sentence_commit_decision(
            SentenceCommitDecision(commit_text="Hello there.", commit_separator="", partial_text="")
        )

        self.assertEqual(controller.injector.calls, [("commit", "Hello there."), ("append", " ")])
        self.assertTrue(controller._silence_suffix_already_inserted)

    def test_sentence_commit_with_partial_tail_does_not_eagerly_append_space(self) -> None:
        controller = self._make_controller()

        controller._apply_sentence_commit_decision(
            SentenceCommitDecision(commit_text="Hello there.", commit_separator=" ", partial_text="How are you")
        )

        self.assertEqual(
            controller.injector.calls,
            [("commit", "Hello there."), ("append", " "), ("partial", "How are you")],
        )
        self.assertFalse(controller._silence_suffix_already_inserted)

    def test_silence_suffix_is_not_duplicated_after_eager_space(self) -> None:
        controller = self._make_controller()
        controller._silence_suffix_already_inserted = True

        controller._append_configured_silence_suffix(committed_any=True)

        self.assertEqual(controller.injector.calls, [])

    def test_silence_suffix_still_appends_when_not_already_inserted(self) -> None:
        controller = self._make_controller()

        controller._append_configured_silence_suffix(committed_any=True)

        self.assertEqual(controller.injector.calls, [("append", " ")])

    def test_prepare_transcriber_for_recording_loads_model(self) -> None:
        controller = self._make_controller(low_vram_mode=True)

        controller._prepare_transcriber_for_recording()

        self.assertEqual(controller.transcriber.ensure_loaded_calls, 1)

    def test_prepare_transcriber_shows_loading_indicator_for_low_vram_cold_load(self) -> None:
        controller = self._make_controller(low_vram_mode=True)

        controller._prepare_transcriber_for_recording()

        self.assertEqual(controller.tray.loading_calls, [True, False])

    def test_prepare_transcriber_skips_loading_indicator_when_model_already_loaded(self) -> None:
        controller = self._make_controller(low_vram_mode=True)
        controller.transcriber.is_loaded = True

        controller._prepare_transcriber_for_recording()

        self.assertEqual(controller.tray.loading_calls, [])

    def test_cleanup_transcriber_unloads_only_in_low_vram_mode(self) -> None:
        low_vram_controller = self._make_controller(low_vram_mode=True)
        normal_controller = self._make_controller(low_vram_mode=False)

        low_vram_controller._cleanup_transcriber_after_recording()
        normal_controller._cleanup_transcriber_after_recording()

        self.assertEqual(low_vram_controller.transcriber.unload_calls, 1)
        self.assertEqual(normal_controller.transcriber.unload_calls, 0)


if __name__ == "__main__":
    unittest.main()
