import unittest

from spokentext.hotkeys import DoubleModifierDetector, HotkeyEvent


class DoubleModifierDetectorTests(unittest.TestCase):
    def test_double_ctrl_any_triggers_within_window(self) -> None:
        detector = DoubleModifierDetector("double_ctrl_any", window_seconds=0.45)
        self.assertFalse(detector.feed(HotkeyEvent("ctrl_l", 1.0)))
        self.assertTrue(detector.feed(HotkeyEvent("ctrl_r", 1.3)))

    def test_wrong_modifier_is_ignored(self) -> None:
        detector = DoubleModifierDetector("double_alt_right", window_seconds=0.45)
        self.assertFalse(detector.feed(HotkeyEvent("alt_l", 1.0)))
        self.assertFalse(detector.feed(HotkeyEvent("alt_l", 1.2)))
        self.assertFalse(detector.feed(HotkeyEvent("alt_r", 1.4)))

    def test_timeout_resets_tap_chain(self) -> None:
        detector = DoubleModifierDetector("double_shift_any", window_seconds=0.30)
        self.assertFalse(detector.feed(HotkeyEvent("shift", 1.0)))
        self.assertFalse(detector.feed(HotkeyEvent("shift", 1.5)))
        self.assertTrue(detector.feed(HotkeyEvent("shift", 1.7)))


if __name__ == "__main__":
    unittest.main()

