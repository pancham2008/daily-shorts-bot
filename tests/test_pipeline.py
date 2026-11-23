"""Automated test suite for PanchamDocs v8 (Weird Stories + AI Scene Director Manager + Fixed Captions)."""

import tempfile
import unittest
from pathlib import Path

from src.generate_voice import _attach_punctuation
from src.quality_manager import delete_rejected_artifacts, review_rendered_short
from src.render_video import build_sfx_wav, build_warm_bgm_wav, sync_scenes_to_narration
from src.scene_director import direct_scenes_for_script


class TestWeirdStoriesAndSceneDirector(unittest.TestCase):
    def test_scene_director_picks_exact_matching_worlds_without_forced_buildings(self):
        script = (
            "A stubborn goat accidentally won the town election! "
            "He marched straight into the courtroom wearing a tiny crown. "
            "Then he escaped to the beach with four thousand rubber ducks. "
            "Would you vote for Mayor Goat? Comment YES or NO!"
        )
        scenes = direct_scenes_for_script(script, "Mayor Goat")
        self.assertEqual(len(scenes), 5)
        self.assertEqual(scenes[0]["character"], "goat_sidekick")
        self.assertEqual(scenes[1]["environment"], "courtroom")
        self.assertEqual(scenes[1]["prop"], "trophy_crown")
        self.assertEqual(scenes[2]["environment"], "ocean_beach")
        self.assertEqual(scenes[2]["prop"], "rubber_duck")
        self.assertTrue(scenes[-1]["is_cta"])

    def test_em_dash_no_longer_duplicates_caption_words(self):
        script = "Every month—without even knowing it."
        events = [
            {"word": "Every", "start": 0.0, "end": 0.3},
            {"word": "month", "start": 0.3, "end": 0.6},
            {"word": "without", "start": 0.6, "end": 1.0},
            {"word": "even", "start": 1.0, "end": 1.3},
            {"word": "knowing", "start": 1.3, "end": 1.6},
            {"word": "it", "start": 1.6, "end": 1.9},
        ]
        fixed = _attach_punctuation(events, script)
        words = [e["word"] for e in fixed]
        self.assertEqual(words, ["Every", "month", "without", "even", "knowing", "it."])

    def test_quality_manager_and_audio(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            bad = tdp / "bad.mp4"
            bad.write_bytes(b"bad")
            self.assertFalse(review_rendered_short(bad, {"script": "hi"}, [], [])["approved"])
            delete_rejected_artifacts(bad)
            self.assertFalse(bad.exists())
            build_sfx_wav(8.0, [], tdp / "sfx.wav")
            build_warm_bgm_wav(8.0, tdp / "bgm.wav", twist_drop_sec=2.5)
            self.assertGreater((tdp / "sfx.wav").stat().st_size, 80_000)


if __name__ == "__main__":
    unittest.main()
