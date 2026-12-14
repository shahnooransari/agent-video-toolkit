"""voiceover.py --words: the take's word timings, from the character timings ElevenLabs returns with it."""
import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import voiceover  # noqa: E402


def timed(text: str, step: float = 0.1) -> tuple[list[str], list[float], list[float]]:
    """Character timings for text: one character every `step` seconds."""
    chars = list(text)
    return chars, [round(i * step, 3) for i in range(len(chars))], [round((i + 1) * step, 3) for i in range(len(chars))]


def alignment(text: str) -> SimpleNamespace:
    chars, starts, ends = timed(text)
    return SimpleNamespace(characters=chars, character_start_times_seconds=starts, character_end_times_seconds=ends)


class AlignmentToWords(unittest.TestCase):
    def test_words_keep_their_punctuation(self):
        words = voiceover.alignment_to_words(*timed("Hit subscribe, jump in!"))
        self.assertEqual([w["text"] for w in words], ["Hit", "subscribe,", "jump", "in!"])
        self.assertEqual({w["type"] for w in words}, {"word"})
        self.assertEqual((words[0]["start"], words[0]["end"]), (0.0, 0.3))
        self.assertEqual((words[1]["start"], words[1]["end"]), (0.4, 1.4))

    def test_tags_stay_whole_and_are_marked(self):
        words = voiceover.alignment_to_words(*timed("[excited] Go [speaking softly] now"))
        self.assertEqual(
            [(w["text"], w["type"]) for w in words],
            [("[excited]", "tag"), ("Go", "word"), ("[speaking softly]", "tag"), ("now", "word")],
        )

    def test_spaces_between_words_and_rounding(self):
        words = voiceover.alignment_to_words(["A", " ", " ", "b"], [0.00001, 0.1, 0.2, 0.30004],
                                             [0.09996, 0.2, 0.3, 0.4])
        self.assertEqual(words, [{"text": "A", "type": "word", "start": 0.0, "end": 0.1},
                                 {"text": "b", "type": "word", "start": 0.3, "end": 0.4}])

    def test_scale_words(self):
        words = [{"text": "a", "type": "word", "start": 1.0, "end": 2.0}]
        self.assertEqual(voiceover.scale_words(words, 1 / 0.8),
                         [{"text": "a", "type": "word", "start": 1.25, "end": 2.5}])


class GenerateWithWords(unittest.TestCase):
    """generate_single_audio with fake clients: nothing is sent to ElevenLabs."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, value in (("record_tts", None), ("get_audio_duration", 2.5)):
            patch = mock.patch.object(voiceover, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)

    def generate(self, client, script, model, words=None):
        return voiceover.generate_single_audio(client, script, self.dir / "take.mp3", "VOICE", model,
                                               0.45, 0.75, 0.0, 1.0, words_path=words)

    def test_text_to_speech_model(self):
        client = mock.Mock()
        client.text_to_speech.convert_with_timestamps.return_value = SimpleNamespace(
            audio_base_64=base64.b64encode(b"mp3").decode(), alignment=alignment("Build it."),
            normalized_alignment=None)
        words = self.dir / "take.words.json"
        result = self.generate(client, "Build it.", "eleven_multilingual_v2", words)
        self.assertEqual((self.dir / "take.mp3").read_bytes(), b"mp3")
        client.text_to_speech.convert.assert_not_called()
        self.assertEqual([w["text"] for w in json.loads(words.read_text())], ["Build", "it."])
        self.assertEqual((result["words"], result["word_count"]), (str(words), 2))

    def test_dialogue_model(self):
        al = alignment("[excited] Play it.")
        dialogue = mock.Mock(return_value={"chunks": 1, "alignment": {
            "characters": al.characters, "starts": al.character_start_times_seconds,
            "ends": al.character_end_times_seconds}})
        words = self.dir / "take.words.json"
        with mock.patch.object(voiceover, "generate_dialogue_audio", dialogue):
            result = self.generate(mock.Mock(), "[excited] Play it.", "eleven_v4", words)
        self.assertTrue(dialogue.call_args.kwargs["with_timestamps"])
        self.assertEqual([(w["text"], w["type"]) for w in json.loads(words.read_text())],
                         [("[excited]", "tag"), ("Play", "word"), ("it.", "word")])
        self.assertEqual(result["word_count"], 2)

    def test_pace_clamp_stretches_the_words(self):
        client = mock.Mock()
        client.text_to_speech.convert_with_timestamps.return_value = SimpleNamespace(
            audio_base_64=base64.b64encode(b"mp3").decode(), alignment=alignment("Go"), normalized_alignment=None)

        def clamped(result, script, max_wpm):
            result["pace_adjusted"] = {"atempo": 0.8}

        words = self.dir / "take.words.json"
        with mock.patch.object(voiceover, "_apply_pacing_qc", side_effect=clamped):
            self.generate(client, "Go", "eleven_multilingual_v2", words)
        self.assertEqual(json.loads(words.read_text()), [{"text": "Go", "type": "word", "start": 0.0, "end": 0.25}])

    def test_without_words_the_request_is_unchanged(self):
        client = mock.Mock()
        client.text_to_speech.convert.return_value = iter([b"mp3"])
        result = self.generate(client, "Hi.", "eleven_multilingual_v2")
        client.text_to_speech.convert_with_timestamps.assert_not_called()
        self.assertNotIn("words", result)
        self.assertEqual((self.dir / "take.mp3").read_bytes(), b"mp3")


class WordsArgument(unittest.TestCase):
    def run_main(self, *argv: str) -> tuple[int, str]:
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["voiceover.py", *argv]), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as cm:
                voiceover.main()
        return cm.exception.code, err.getvalue()

    def test_refused_per_scene(self):
        code, err = self.run_main("--scene-dir", "scenes", "--words", "w.json")
        self.assertEqual(code, 1)
        self.assertIn("--words needs ElevenLabs in single-file mode", err)

    def test_refused_for_other_providers(self):
        code, err = self.run_main("--provider", "qwen3", "--output", "o.mp3", "--words", "w.json")
        self.assertEqual(code, 1)
        self.assertIn("--words needs ElevenLabs", err)


if __name__ == "__main__":
    unittest.main()
