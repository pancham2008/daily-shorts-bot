"""Automated test suite for PanchamDocs v6 Modern Marionette Cinema + AI Manager + CEO Agent."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

from src.channel_ceo_agent import evaluate_video_lifecycle, run_ceo_channel_audit
from src.generate_script import normalize_scenes
from src.generate_voice import _fallback_word_timings, group_words_into_captions
from src.quality_manager import delete_rejected_artifacts, review_rendered_short
from src.render_video import build_sfx_wav, build_warm_bgm_wav, sync_scenes_to_narration
from src.reply_comments import classify_comment
from src.utils import atomic_write_json, redact_secrets, safe_read_json


class TestModernMarionetteFactory(unittest.TestCase):
    def test_marionette_scenes_and_word_sync(self):
        raw = [
            {"scene_type": "hero_closeup", "setting": "cafe", "narration": "That $5 latte costs $7.25."},
            {"scene_type": "receipt_reveal", "setting": "cafe", "narration": "Look at the hidden cup fee.", "items": ["LATTE: $5", "FEE: +$2.25"]},
            {"scene_type": "cta_finale", "setting": "cafe", "narration": "Comment YES or NO!"},
        ]
        scenes = normalize_scenes(raw)
        self.assertGreaterEqual(len(scenes), 8)
        self.assertEqual(scenes[-1]["scene_type"], "cta_finale")
        self.assertEqual(scenes[1]["items"], [["LATTE", "$5"], ["FEE", "+$2.25"]])

        words = _fallback_word_timings(" ".join(s["narration"] for s in scenes if s["narration"]), 14.0)
        caps = group_words_into_captions(words, max_words=3)
        synced = sync_scenes_to_narration(scenes, caps, 14.0)
        self.assertEqual(synced[0]["startSec"], 0.0)
        self.assertEqual(synced[-1]["endSec"], 14.0)

    def test_quality_manager_rejects_and_deletes_corrupt_video(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.mp4"
            bad.write_bytes(b"corrupt")
            verdict = review_rendered_short(bad, {"script": "tiny"}, [], [])
            self.assertFalse(verdict["approved"])
            delete_rejected_artifacts(bad)
            self.assertFalse(bad.exists())

    def test_ceo_agent_and_audio_synthesis(self):
        now = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)
        flop = {
            "video_id": "v99",
            "title": "Old",
            "topic": "Coffee",
            "uploaded_at": (now - timedelta(days=16)).isoformat(),
            "rescued_at": (now - timedelta(days=9)).isoformat(),
            "views": 18,
            "likes": 0,
            "comments": 0,
            "metrics_status": "api_ok",
        }
        act, _ = evaluate_video_lifecycle(flop, now, flop_action="private")
        self.assertEqual(act, "PRIVATE_FLOP")

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            res = run_ceo_channel_audit([flop], tdp / "ceo.json", {"enabled": True}, youtube_client=MagicMock())
            self.assertEqual(res["actions"][0]["action"], "PRIVATED_FLOP")
            build_sfx_wav(8.0, normalize_scenes([]), tdp / "sfx.wav")
            build_warm_bgm_wav(8.0, tdp / "bgm.wav", twist_drop_sec=2.5)
            self.assertGreater((tdp / "sfx.wav").stat().st_size, 80_000)

        tok = "gsk_" + "1234567890abcdef"
        self.assertNotIn(tok, redact_secrets(f"err {tok}"))
        self.assertEqual(classify_comment("Check https://scam.example"), "spam")


    def test_python_dollar_math_verifier_autocorrects_total(self):
        from src.math_verifier import verify_and_fix_scene_math

        scenes = [
            {"scene_number": 4, "scene_type": "receipt_reveal", "items": [["BASE LATTE", "$5.00"], ["HIDDEN FEE", "+$2.25"], ["REAL TOTAL", "$9.99"]]}
        ]
        fixed, warns = verify_and_fix_scene_math(scenes)
        self.assertEqual(len(warns), 1)
        self.assertEqual(fixed[0]["items"][2][1], "$7.25")


if __name__ == "__main__":
    unittest.main()
