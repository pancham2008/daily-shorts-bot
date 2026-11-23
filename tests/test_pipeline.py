"""Automated test suite for PanchamDocs v10 (Cloudflare Free FLUX AI Art + 10-Specialist Master Audit Board)."""

import tempfile
import unittest
from pathlib import Path

from src.generate_voice import _attach_punctuation
from src.scene_director import direct_scenes_for_script
from src.stage_managers import (
    TEN_SPECIALIST_CRITICS,
    review_audio_captions_stage,
    review_scenes_stage,
    review_script_stage,
    run_ten_manager_super_audit,
)


class TestV10FluxAndTenManagers(unittest.TestCase):
    def test_ten_specialist_board_configured_and_runs_offline(self):
        self.assertEqual(len(TEN_SPECIALIST_CRITICS), 10)
        res = run_ten_manager_super_audit(
            {"title": "Mayor Squirrel #Shorts", "script": "Test script"},
            [{"narration": "A squirrel signed a deed.", "image_prompt": "A furry squirrel signing a paper deed in a cozy office", "imageSrc": "art/scene_00.jpg"}],
            {"duration": 42.0},
            min_score=8.5,
        )
        self.assertTrue(res["approved"])
        self.assertGreaterEqual(res["score"], 8.5)

    def test_scene_director_builds_detailed_prompts_for_every_sentence(self):
        script = "Gerald the squirrel marched into a real estate office. He signed the deed with his tiny paw. Then he opened a glowing donut shop next door. Would you visit his shop? Comment YES or NO!"
        scenes = direct_scenes_for_script(script, "Gerald the Squirrel")
        self.assertGreaterEqual(len(scenes), 4)
        self.assertTrue(all(len(s["image_prompt"]) > 20 for s in scenes))
        self.assertTrue(scenes[-1]["is_cta"])
        self.assertTrue(review_scenes_stage(scenes)["approved"])

    def test_script_and_caption_managers(self):
        self.assertFalse(review_script_stage({"script": "Hey guys—bad intro"})["approved"])
        ev = [{"word": w, "start": 0.0, "end": 0.2} for w in ["Every", "month", "without", "it"]]
        self.assertEqual([x["word"] for x in _attach_punctuation(ev, "Every month—without it.")], ["Every", "month", "without", "it."])

        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.mp3"
            f.write_bytes(b"0" * 30_000)
            dup = [{"text": "NO NO", "words": [{"word": "NO"}, {"word": "NO"}]}] * 8
            self.assertFalse(review_audio_captions_stage(f, dup)["approved"])


if __name__ == "__main__":
    unittest.main()
