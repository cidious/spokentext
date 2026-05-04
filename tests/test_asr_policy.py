import unittest

from spokentext.asr import AntiHallucinationPolicy
from spokentext.models import ASRResult, SegmentMeta


class AntiHallucinationPolicyTests(unittest.TestCase):
    def test_policy_rejects_low_confidence_and_no_speech(self) -> None:
        policy = AntiHallucinationPolicy(min_avg_logprob=-1.0, max_no_speech_prob=0.5)
        self.assertTrue(policy.accept_segment(SegmentMeta("hello", avg_logprob=-0.2, no_speech_prob=0.1)))
        self.assertFalse(policy.accept_segment(SegmentMeta("bad", avg_logprob=-1.8, no_speech_prob=0.1)))
        self.assertFalse(policy.accept_segment(SegmentMeta("noise", avg_logprob=-0.2, no_speech_prob=0.8)))

    def test_filter_result_cleans_repetition(self) -> None:
        policy = AntiHallucinationPolicy()
        result = ASRResult(
            text="",
            segments=[
                SegmentMeta("hello hello hello hello", avg_logprob=-0.1, no_speech_prob=0.1),
                SegmentMeta("!!!", avg_logprob=-0.1, no_speech_prob=0.1),
            ],
        )
        filtered = policy.filter_result(result)
        self.assertEqual(filtered.text, "hello !")


if __name__ == "__main__":
    unittest.main()

