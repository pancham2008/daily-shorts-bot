"""Automated test suite for PanchamDocs v4 (Real-Footage Cinema + AI Quality Manager Approval Gate)."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.fetch_footage import _pick_best_pexels_file
from src.generate_script import normalize_scenes
from src.generate_voice import _fallback_word_timings, group_words_into_captions
from src.quality_manager import delete_rejected_artifacts, review_rendered_short
from src.render_video import build_sfx_wav, build_warm_bgm_wav, sync_scenes_to_narration
from src.reply_comments import classify_comment
from src.utils import atomic_write_json, redact_secrets, safe_read_json


class TestRealFootageAndQualityManager(unittest.TestCase):
    def test_pexels_portrait_selector(self):
        files = [
            {"file_type": "video/mp4", "width": 1920, "height": 1080, "link": "https://example.com/land.mp4"},
            {"file_type": "video/mp4", "width": 720, "height": 1280, "link": "https://example.com/port720.mp4"},
        ]
        self.assertEqual(_pick_best_pexels_file(files), "https://example.com/port720.mp4")

    def test_word_to_word_scene_sync_and_no_fake_prices(self):
        raw = [
            {"narration": "That $5 latte costs more.", "video_query": "barista pouring latte", "overlay_type": "receipt_card", "items": []},
            {"narration": "Look at the hidden fees.", "video_query": "coffee shop receipt", "overlay_type": "receipt_card", "items": ["LATTE: $5", "FEE: +$2.25"]},
            {"narration": "Comment YES or NO!", "video_query": "person drinking coffee", "overlay_type": "cta_subscribe", "items": []},
        ]
        scenes = normalize_scenes(raw)
        self.assertEqual(scenes[0]["overlay_type"], "none")
        self.assertEqual(scenes[1]["overlay_type"], "receipt_card")
        self.assertEqual(scenes[-1]["overlay_type"], "cta_subscribe")

        words = _fallback_word_timings(" ".join(s["narration"] for s in scenes if s["narration"]), 15.0)
        caps = group_words_into_captions(words, max_words=3)
        synced = sync_scenes_to_narration(scenes, caps, 15.0)
        self.assertEqual(synced[0]["startSec"], 0.0)
        self.assertEqual(synced[-1]["endSec"], 15.0)

    def test_quality_manager_rejects_bad_video_and_deletes_files(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            bad_mp4 = tdp / "bad_short.mp4"
            bad_mp4.write_bytes(b"too small corrupt")
            verdict = review_rendered_short(bad_mp4, {"script": "tiny"}, [], [])
            self.assertFalse(verdict["approved"])
            self.assertTrue(len(verdict["fixes_required"]) > 0)

            delete_rejected_artifacts(bad_mp4)
            self.assertFalse(bad_mp4.exists())

    def test_quality_manager_rejects_low_footage_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            bgm = build_warm_bgm_wav(25.0, tdp / "bgm.wav")
            sample = tdp / "sample.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=#1e293b:s=1080x1920:d=25:r=15",
                    "-i", str(bgm), "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(sample),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            script = " ".join(["coffee"] * 120)
            caps = [{"text": "coffee", "start": i, "end": i + 0.5} for i in range(15)]
            scenes = [{"video_query": "coffee", "videoSrc": ""} for _ in range(8)]
            with patch.dict(os.environ, {"PIXABAY_API_KEY": "dummy_key"}):
                verdict = review_rendered_short(sample, {"script": script}, scenes, caps)
            self.assertFalse(verdict["approved"])
            self.assertTrue(any("real stock video" in f for f in verdict["fixes_required"]))

    def test_utils_and_moderation(self):
        tok = "gsk_" + "1234567890abcdef"
        self.assertNotIn(tok, redact_secrets(f"err {tok}"))
        self.assertEqual(classify_comment("Check https://scam.example"), "spam")
        self.assertEqual(classify_comment("How do I cancel?"), "question")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "s.json"
            atomic_write_json(p, {"a": 1})
            atomic_write_json(p, {"a": 2})
            p.write_text("{corrupt", encoding="utf-8")
            self.assertEqual(safe_read_json(p, {"a": 0})["a"], 1)


if __name__ == "__main__":
    unittest.main()
