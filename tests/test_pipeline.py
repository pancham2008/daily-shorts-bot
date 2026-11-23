"""Automated test suite for PanchamDocs v9 (4 Strict Stage Managers + Weird Stories + Scene Director)."""

import tempfile
import unittest
from pathlib import Path

from src.generate_voice import _attach_punctuation
from src.scene_director import direct_scenes_for_script
from src.stage_managers import review_audio_captions_stage, review_scenes_stage, review_script_stage


class TestV9StageManagers(unittest.TestCase):
    def test_script_manager_rejects_em_dash_and_boring_intro(self):
        bad = {"script": "Hey guys, today we look at a cat—who became mayor of a tiny town."}
        res = review_script_stage(bad, min_score=8.5)
        self.assertFalse(res["approved"])
        self.assertTrue(len(res["fixes"]) >= 2)

    def test_scene_manager_rejects_repetitive_environments(self):
        rep = [{"environment": "city_street", "narration": f"Line {i}", "is_cta": i == 5} for i in range(6)]
        res = review_scenes_stage(rep, min_score=8.5)
        self.assertFalse(res["approved"])
        self.assertTrue(any("repetitive" in f.lower() for f in res["fixes"]))

    def test_audio_manager_catches_duplicate_caption_words(self):
        with tempfile.TemporaryDirectory() as td:
            fake_mp3 = Path(td) / "v.mp3"
            fake_mp3.write_bytes(b"0" * 30_000)
            dup_caps = [
                {"text": "WITHOUT WITHOUT", "words": [{"word": "WITHOUT"}, {"word": "WITHOUT"}]},
            ] * 8
            res = review_audio_captions_stage(fake_mp3, dup_caps)
            self.assertFalse(res["approved"])
            self.assertTrue(any("Duplicate" in f for f in res["fixes"]))

    def test_scene_director_and_em_dash_fix(self):
        script = (
            "A stubborn goat accidentally won the town election! "
            "He marched straight into the courtroom wearing a tiny crown. "
            "Then he escaped to the beach with four thousand rubber ducks. "
            "Would you vote for Mayor Goat? Comment YES or NO!"
        )
        scenes = direct_scenes_for_script(script, "Mayor Goat")
        self.assertEqual(scenes[1]["environment"], "courtroom")
        self.assertEqual(scenes[2]["environment"], "ocean_beach")

        ev = [{"word": w, "start": 0.0, "end": 0.2} for w in ["Every", "month", "without", "knowing", "it"]]
        fixed = _attach_punctuation(ev, "Every month—without knowing it.")
        self.assertEqual([x["word"] for x in fixed], ["Every", "month", "without", "knowing", "it."])


if __name__ == "__main__":
    unittest.main()
