"""Automated test suite for PanchamDocs daily-shorts-bot v2 (runs offline with zero paid APIs)."""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

from src.analyze_performance import analyze_channel_performance, compute_engagement_score
from src.fetch_trending import is_duplicate_topic, parse_rss_items, score_topic_item
from src.generate_script import normalize_scenes
from src.generate_voice import _fallback_word_timings, group_words_into_captions
from src.render_video import build_sfx_wav, build_warm_bgm_wav, sync_scenes_to_sentences
from src.reply_comments import classify_comment
from src.upload_youtube import check_duplicate_upload, verify_video_processing
from src.utils import atomic_write_json, redact_secrets, safe_read_json


class TestUtilsAndRecovery(unittest.TestCase):
    def test_atomic_json_backup_and_corruption_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.json"
            atomic_write_json(p, {"videos": [{"id": "v1"}]})
            atomic_write_json(p, {"videos": [{"id": "v1"}, {"id": "v2"}]})
            # Corrupt primary file
            p.write_text("{broken json!!!", encoding="utf-8")
            recovered = safe_read_json(p, {"videos": []})
            self.assertEqual(len(recovered["videos"]), 1)
            self.assertEqual(recovered["videos"][0]["id"], "v1")

    def test_secret_redaction(self):
        tok_a = "gsk_" + "1234567890abcdef"
        tok_b = "GOCSPX-" + "dummy987654321"
        tok_c = "1//" + "0gAbCdEfGhIjKlMnOpQrSt"
        sample = f"Error with {tok_a} and {tok_b} and {tok_c}"
        redacted = redact_secrets(sample)
        self.assertNotIn(tok_a, redacted)
        self.assertNotIn(tok_b, redacted)
        self.assertNotIn(tok_c, redacted)
        self.assertIn("[REDACTED]", redacted)


class TestTrendingRSS(unittest.TestCase):
    def test_parse_score_and_dedupe(self):
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss><channel>
          <item>
            <title>Airlines add new $45 hidden seat fee for US flyers - Reuters</title>
            <link>https://example.com/airline-fee</link>
            <pubDate>Mon, 23 Nov 2026 04:00:00 GMT</pubDate>
            <source>Reuters</source>
          </item>
        </channel></rss>"""
        items = parse_rss_items(xml)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["publisher"], "Reuters")
        score = score_topic_item(items[0], now_utc=datetime(2026, 11, 23, 5, 0, tzinfo=timezone.utc))
        self.assertGreater(score, 8.0)
        self.assertTrue(is_duplicate_topic(items[0]["title"], ["Airlines hidden seat flyers fee breakdown"]))
        self.assertFalse(is_duplicate_topic(items[0]["title"], ["Coffee shop decoy cup sizing"]))


class TestStoryboardAndCaptions(unittest.TestCase):
    def test_normalize_scenes_enforces_10_scenes_no_duplicate_bars_and_cta_finale(self):
        raw = [
            {"visual": "dynamic_bars", "items": ["A: $10", "B: $20", "C: $30"]},
            {"visual": "dynamic_bars", "items": ["X: $1", "Y: $2", "Z: $3"]},
            {"visual": "phone_trap", "items": ["DEAL: $19", "AUTO: ON", "FEE: +$11"]},
        ]
        scenes = normalize_scenes(raw)
        self.assertEqual(len(scenes), 10)
        self.assertEqual(scenes[-1]["visual"], "cta_finale")
        self.assertLessEqual(sum(1 for s in scenes if s["visual"] == "dynamic_bars"), 1)

    def test_captions_never_cross_sentence_punctuation(self):
        script = "Stop paying $299! Here is the hidden fee. Would you pay it? Comment YES or NO!"
        words = _fallback_word_timings(script, 12.0)
        caps = group_words_into_captions(words, max_words=3)
        for c in caps:
            # No punctuation should appear before the final token of a chunk
            tokens = c["text"].split()
            for tok in tokens[:-1]:
                self.assertFalse(tok.endswith((".", "!", "?", ";")), f"Sentence crossed in chunk: {c['text']}")

        synced = sync_scenes_to_sentences(normalize_scenes([]), caps, 12.0)
        self.assertEqual(synced[0]["startSec"], 0.0)
        self.assertEqual(synced[-1]["endSec"], 12.0)


class TestAudioSynthesis(unittest.TestCase):
    def test_sfx_and_bgm_wav_generation(self):
        with tempfile.TemporaryDirectory() as td:
            sfx_path = Path(td) / "sfx.wav"
            bgm_path = Path(td) / "bgm.wav"
            scenes = sync_scenes_to_sentences(normalize_scenes([]), [], 10.0)
            build_sfx_wav(10.0, scenes, sfx_path)
            build_warm_bgm_wav(10.0, bgm_path, twist_drop_sec=3.0)
            self.assertGreater(sfx_path.stat().st_size, 100_000)
            self.assertGreater(bgm_path.stat().st_size, 100_000)


class TestAnalyticsCommentsAndUploadGuards(unittest.TestCase):
    def test_analytics_offline_and_engagement_score(self):
        self.assertGreater(compute_engagement_score(1000, 80, 15), compute_engagement_score(1000, 5, 0))
        self.assertEqual(compute_engagement_score(None, None, None), 0.0)
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            hist = tdp / "video_history.json"
            rep = tdp / "performance_report.json"
            strat = tdp / "strategy_memory.json"
            atomic_write_json(
                hist,
                {
                    "videos": [
                        {"video_id": "a", "topic": "T1", "video_type": "retail_pricing_trap", "hook_style": "dollar_shock", "views": 100, "likes": 10, "comments": 2, "score": 300, "metrics_status": "api_ok"},
                        {"video_id": "b", "topic": "T2", "video_type": "tech_app_dark_pattern", "hook_style": "brand_expose", "views": 900, "likes": 90, "comments": 20, "score": 3000, "metrics_status": "api_ok"},
                        {"video_id": "c", "topic": "T3", "video_type": "travel_airline_scam", "hook_style": "urgent_warning", "views": 120, "likes": 8, "comments": 1, "score": 280, "metrics_status": "api_ok"},
                    ]
                },
            )
            res = analyze_channel_performance(hist, rep, strat, skip_network=True)
            self.assertEqual(res["part2_target"]["video_id"], "b")
            self.assertTrue(rep.exists())

    def test_comment_moderation_classifier(self):
        self.assertEqual(classify_comment("Check my crypto link https://scam.example"), "spam")
        self.assertEqual(classify_comment("Send me your API key or I will sue you"), "high_risk")
        self.assertEqual(classify_comment("How do I cancel the auto-renew on iPhone?"), "question")
        self.assertEqual(classify_comment("YES happened to me last week!"), "normal")

    def test_duplicate_upload_and_processing_check(self):
        today = datetime.now(timezone.utc).isoformat()
        hist = [{"topic": "Cybercab Fee", "title": "The $299 Trap #Shorts", "uploaded_at": today}]
        self.assertTrue(check_duplicate_upload(hist, "Cybercab Fee", "Other Title"))
        self.assertFalse(check_duplicate_upload(hist, "New Topic", "New Title"))

        mock_yt = MagicMock()
        mock_yt.videos.return_value.list.return_value.execute.return_value = {
            "items": [{"status": {"uploadStatus": "processed"}, "processingDetails": {"processingStatus": "succeeded"}}]
        }
        ok, note = verify_video_processing(mock_yt, "vid123")
        self.assertTrue(ok)
        self.assertIn("succeeded", note)


if __name__ == "__main__":
    unittest.main()
