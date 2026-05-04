import unittest

import numpy as np

from spokentext.audio import AudioRecorder


class AudioRecorderActivityTests(unittest.TestCase):
    def test_requires_multiple_voiced_chunks_to_start_speech(self) -> None:
        recorder = AudioRecorder(rms_threshold=0.01)
        recorder._process_chunk(np.ones(1600, dtype=np.float32) * 0.02, observed_at=1.0)
        self.assertFalse(recorder.speech_started)
        recorder._process_chunk(np.ones(1600, dtype=np.float32) * 0.02, observed_at=1.1)
        self.assertTrue(recorder.speech_started)
        self.assertEqual(recorder.last_voice_activity_monotonic, 1.1)

    def test_noise_floor_does_not_trigger_speech(self) -> None:
        recorder = AudioRecorder(rms_threshold=0.01)
        for idx in range(20):
            recorder._process_chunk(np.ones(1600, dtype=np.float32) * 0.003, observed_at=1.0 + idx * 0.05)
        self.assertFalse(recorder.speech_started)

    def test_reset_utterance_clears_activity_state(self) -> None:
        recorder = AudioRecorder(rms_threshold=0.01)
        recorder._process_chunk(np.ones(1600, dtype=np.float32) * 0.02, observed_at=1.0)
        recorder._process_chunk(np.ones(1600, dtype=np.float32) * 0.02, observed_at=1.1)
        recorder.reset_utterance()
        self.assertFalse(recorder.speech_started)
        self.assertEqual(recorder.last_voice_activity_monotonic, 0.0)


if __name__ == "__main__":
    unittest.main()

