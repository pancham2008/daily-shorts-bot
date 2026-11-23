"""Automated test suite for PanchamDocs v12 (All-5 Dominating Mix + 8-Step Cinema FLUX + Strict 8.8/10 Managers)."""

import tempfile
import unittest
from pathlib import Path

from src.analyze_performance import VIDEO_TYPES
from src.generate_voice import _attach_punctuation
from src.scene_director import direct_scenes_for_script
from src.stage_managers import (
    TEN_SPECIALIST_CRITICS,
    review_audio_captions_stage,
    review_scenes_stage,
    review_script_stage,
    run_ten_manager_super_audit,
)


class TestV12CinemaMaster(unittest.TestCase):
    def test_five_dominating_pillars_configured(self):
        self.assertEqual(len(VIDEO_TYPES), 5)
        self.assertIn("genius_heists_escapes", VIDEO_TYPES)
        self.assertIn("real_survival_miracles", VIDEO_TYPES)
        self.assertIn("historical_mysteries_treasures", VIDEO_TYPES)
        self.assertIn("fbi_psychology_power", VIDEO_TYPES)
        self.assertIn("mega_engineering_disasters", VIDEO_TYPES)

    def test_strict_managers_reject_weak_scripts_and_vague_scenes(self):
        self.assertFalse(review_script_stage({"script": "Hey guys today we talk about history."})["approved"])
        vague_scenes = [{"image_prompt": "a boat", "narration": "He sailed."}] * 6
        self.assertFalse(review_scenes_stage(vague_scenes)["approved"])

    def test_scene_director_and_ten_manager_board(self):
        self.assertEqual(len(TEN_SPECIALIST_CRITICS), 10)
        sents = [f"At minute {i}, the storm tore across the dark Atlantic deck while the captain held the wheel." for i in range(1, 9)]
        scenes = direct_scenes_for_script(" ".join(sents), "Survival at Sea")
        self.assertGreaterEqual(len(scenes), 6)
        self.assertTrue(review_scenes_stage(scenes)["approved"])
        res = run_ten_manager_super_audit({"title": "438 Days Lost at Sea #Shorts", "script": " ".join(sents)}, scenes, {"duration": 72.0}, min_score=8.8)
        self.assertTrue(res["approved"])

    def test_caption_em_dash_and_duplicate_guard(self):
        ev = [{"word": w, "start": 0.0, "end": 0.2} for w in ["At", "midnight", "without", "warning"]]
        self.assertEqual([x["word"] for x in _attach_punctuation(ev, "At midnight—without warning.")], ["At", "midnight", "without", "warning."])
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.mp3"
            f.write_bytes(b"0" * 30_000)
            dup = [{"text": "NO NO", "words": [{"word": "NO"}, {"word": "NO"}]}] * 14
            self.assertFalse(review_audio_captions_stage(f, dup)["approved"])


if __name__ == "__main__":
    unittest.main()
