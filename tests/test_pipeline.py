"""Automated test suite for PanchamDocs v13 (Fast-Cut 3-4s Netflix Cinema + Documentary Hooks + Strict 8.8/10 Managers)."""

import tempfile
import unittest
from pathlib import Path

from src.analyze_performance import HOOK_STYLES, VIDEO_TYPES
from src.generate_voice import _attach_punctuation
from src.scene_director import direct_scenes_for_script, split_into_fast_beats
from src.stage_managers import (
    TEN_SPECIALIST_CRITICS,
    review_audio_captions_stage,
    review_scenes_stage,
    review_script_stage,
    run_ten_manager_super_audit,
)


class TestV13FastCutCinema(unittest.TestCase):
    def test_documentary_pillars_and_hooks_have_no_finance_leaks(self):
        self.assertEqual(len(VIDEO_TYPES), 5)
        self.assertNotIn("dollar_shock", HOOK_STYLES)
        self.assertIn("moment_of_crisis", HOOK_STYLES)

    def test_fast_cut_splitter_breaks_long_sentences_into_rapid_beats(self):
        script = " ".join(
            [
                "At 3:07 AM in Boston, two thieves disguised as police officers knocked on the museum side door and tricked the guard.",
                "Inside the quiet gallery, they sliced thirteen priceless paintings straight out of their heavy golden frames before vanishing.",
                "For thirty years, the empty frames have hung on the exact same walls while investigators chased leads across three continents.",
                "One tiny clue on a forgotten security log hinted an insider unlocked the rear alley gate twenty minutes earlier.",
                "Could you have spotted the disguise in the dark? Comment YES or NO and subscribe for more untold true stories!",
            ]
        )
        beats = split_into_fast_beats(script, max_words_per_beat=11)
        self.assertGreaterEqual(len(beats), 10)
        scenes = direct_scenes_for_script(script, "Boston Museum Heist")
        self.assertTrue(review_scenes_stage(scenes)["approved"])

    def test_strict_managers_and_caption_integrity(self):
        self.assertEqual(len(TEN_SPECIALIST_CRITICS), 10)
        self.assertFalse(review_script_stage({"script": "Hey guys today we talk about history."})["approved"])
        ev = [{"word": w, "start": 0.0, "end": 0.2} for w in ["At", "midnight", "without", "warning"]]
        self.assertEqual([x["word"] for x in _attach_punctuation(ev, "At midnight—without warning.")], ["At", "midnight", "without", "warning."])
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.mp3"
            f.write_bytes(b"0" * 30_000)
            dup = [{"text": "NO NO", "words": [{"word": "NO"}, {"word": "NO"}]}] * 14
            self.assertFalse(review_audio_captions_stage(f, dup)["approved"])


    def test_visual_evolution_agents_boost_detail_and_evolve_memory(self):
        from src.visual_evolution_agents import (
            enhance_scenes_with_visual_agents,
            evolve_visual_memory_after_run,
            load_visual_memory,
            score_prompt_detail_level,
        )

        low_score, missing = score_prompt_detail_level("A man standing in a room")
        self.assertLess(low_score, 6)
        self.assertTrue(len(missing) >= 3)

        with tempfile.TemporaryDirectory() as td:
            vmem = Path(td) / "visual_memory.json"
            upgraded = enhance_scenes_with_visual_agents(
                [{"scene_number": 1, "narration": "He opened the vault.", "image_prompt": "A man opening a vault"}],
                "Museum Heist",
                vmem,
            )
            new_score, _ = score_prompt_detail_level(upgraded[0]["image_prompt"])
            self.assertGreaterEqual(new_score, 8)

            evolved = evolve_visual_memory_after_run(vmem, "Museum Heist", 9.1, "Crisp lighting")
            self.assertEqual(evolved["generation"], 2)
            self.assertEqual(load_visual_memory(vmem)["generation"], 2)


if __name__ == "__main__":
    unittest.main()
