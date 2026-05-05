import unittest

from spokentext.sentence_commit import SentenceCommitter, split_completed_sentences, strip_by_word_prefix


class SentenceCommitterTests(unittest.TestCase):
	def test_split_completed_sentences_returns_separator_and_remainder(self) -> None:
		prefix, separator, remainder = split_completed_sentences("Hello there. How are you")
		self.assertEqual(prefix, "Hello there.")
		self.assertEqual(separator, " ")
		self.assertEqual(remainder, "How are you")

	def test_process_partial_commits_sentence_after_two_stable_updates(self) -> None:
		committer = SentenceCommitter(stable_partials_required=2)

		first = committer.process_partial("Hello there.")
		self.assertEqual(first.commit_text, "")
		self.assertEqual(first.partial_text, "Hello there.")

		second = committer.process_partial("Hello there. How are you")
		self.assertEqual(second.commit_text, "Hello there.")
		self.assertEqual(second.commit_separator, " ")
		self.assertEqual(second.partial_text, "How are you")
		self.assertTrue(committer.has_committed_text)

	def test_process_partial_commits_when_completed_prefix_grows(self) -> None:
		committer = SentenceCommitter(stable_partials_required=2)

		committer.process_partial("Hello there.")
		second = committer.process_partial("Hello there. How are you.")

		self.assertEqual(second.commit_text, "Hello there.")
		self.assertEqual(second.commit_separator, " ")
		self.assertEqual(second.partial_text, "How are you.")

	def test_process_partial_commits_when_punctuation_flickers_off_but_speech_continues(self) -> None:
		committer = SentenceCommitter(stable_partials_required=2)

		committer.process_partial("Hello there.")
		second = committer.process_partial("Hello there how are you")

		self.assertEqual(second.commit_text, "Hello there.")
		self.assertEqual(second.commit_separator, " ")
		self.assertEqual(second.partial_text, "how are you")

	def test_remaining_text_removes_committed_prefix_with_separator(self) -> None:
		committer = SentenceCommitter(stable_partials_required=1)
		committer.process_partial("Hello there. How")
		self.assertEqual(committer.remaining_text("Hello there. How are you"), "How are you")

	def test_remaining_text_handles_final_result_without_trailing_separator(self) -> None:
		committer = SentenceCommitter(stable_partials_required=1)
		committer.process_partial("Hello there. How")
		self.assertEqual(committer.remaining_text("Hello there."), "")

	def test_remaining_text_handles_committed_prefix_when_punctuation_drops(self) -> None:
		committer = SentenceCommitter(stable_partials_required=1)
		committer.process_partial("Hello there. How")
		self.assertEqual(committer.remaining_text("Hello there how are you"), "how are you")

	def test_remaining_text_strips_long_committed_prefix_with_drift(self) -> None:
		committer = SentenceCommitter(stable_partials_required=1)
		committer.process_partial("One. Two. Three. Four. Five. Next")
		self.assertEqual(
			committer.remaining_text("One two. three. four. five. Next sentence now"),
			"Next sentence now",
		)

	def test_strip_by_word_prefix_requires_substantial_overlap(self) -> None:
		self.assertIsNone(strip_by_word_prefix("alpha beta", "alpha beta gamma delta"))

	def test_reset_clears_committed_state(self) -> None:
		committer = SentenceCommitter(stable_partials_required=1)
		committer.process_partial("Hello there. How")
		committer.reset()
		self.assertFalse(committer.has_committed_text)
		self.assertEqual(committer.remaining_text("New text"), "New text")


if __name__ == "__main__":
	unittest.main()

