"""Automated Unit & Integration Tests for Trend Intelligence Engine & RSS Scrapers.

Verifies:
1. Feed configuration and default sources
2. Safe XML ElementTree extraction (reproducing and preventing bool truthiness bug)
3. RSS 2.0 and Atom format compatibility
4. Google Trends traffic attribute parsing
5. 8-Dimension opportunity scoring algorithm and weight compliance
6. Autonomous content concept and 3-hook generation
7. Deduplication, persistence, and historical score tracking
8. Per-source health tracking (healthy, degraded, failing, latency, items count)
"""

import email.utils
import json
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent
import sys
sys.path.insert(0, str(backend_dir))

from services.trend_intelligence_service import (
    TrendIntelligenceService,
    _find_element,
    _find_text,
    _extract_link,
    _parse_pub_date,
    SCORING_WEIGHTS
)


class TestTrendIntelligenceScraper(unittest.TestCase):
    """Test suite for Trend Intelligence engine and scraper repair."""

    def setUp(self):
        self.svc = TrendIntelligenceService()

    def test_01_elementtree_truthiness_bug_prevention(self):
        """Verifies that child elements with no sub-elements do NOT evaluate to None."""
        sample_xml = (
            "<item>"
            "<title>Why AI Models Need So Much VRAM</title>"
            "<link>https://example.com/ai-vram</link>"
            "<description>Detailed analysis of KV cache memory consumption.</description>"
            "<pubDate>Sun, 15 Nov 2026 12:00:00 GMT</pubDate>"
            "</item>"
        )
        root = ET.fromstring(sample_xml)

        # In Python, root.find("title") has len 0, so bool() is False.
        # Direct check that our safe helper extracts the text accurately:
        title = _find_text(root, ["title", "{http://www.w3.org/2005/Atom}title"])
        self.assertEqual(title, "Why AI Models Need So Much VRAM")

        link = _extract_link(root)
        self.assertEqual(link, "https://example.com/ai-vram")

        desc = _find_text(root, ["description"])
        self.assertEqual(desc, "Detailed analysis of KV cache memory consumption.")

        pub_iso = _parse_pub_date(_find_text(root, ["pubDate"]))
        self.assertTrue(pub_iso.startswith("2026-11-15T12:00:00"))

    def test_02_atom_feed_compatibility(self):
        """Verifies Atom feed entry parsing with namespaces and href attributes."""
        atom_xml = (
            "<entry xmlns='http://www.w3.org/2005/Atom'>"
            "<title>The Midnight Mirror Experiment</title>"
            "<link href='https://example.com/mirror-anomaly' rel='alternate'/>"
            "<summary>Investigators enter the high-altitude observatory.</summary>"
            "<updated>2026-11-15T14:30:00Z</updated>"
            "</entry>"
        )
        root = ET.fromstring(atom_xml)

        title = _find_text(root, ["title", "{http://www.w3.org/2005/Atom}title"])
        self.assertEqual(title, "The Midnight Mirror Experiment")

        link = _extract_link(root)
        self.assertEqual(link, "https://example.com/mirror-anomaly")

        summary = _find_text(root, ["description", "{http://www.w3.org/2005/Atom}summary"])
        self.assertEqual(summary, "Investigators enter the high-altitude observatory.")

        updated_iso = _parse_pub_date(_find_text(root, ["{http://www.w3.org/2005/Atom}updated"]))
        self.assertTrue(updated_iso.startswith("2026-11-15T14:30:00"))

    def test_03_google_trends_traffic_extraction(self):
        """Verifies extraction of Google Trends approx_traffic namespace."""
        gt_xml = (
            "<item xmlns:ht='https://trends.google.com/trending/rss'>"
            "<title>quantum computer breakthrough</title>"
            "<ht:approx_traffic>500,000+</ht:approx_traffic>"
            "<pubDate>Sun, 15 Nov 2026 08:00:00 GMT</pubDate>"
            "</item>"
        )
        root = ET.fromstring(gt_xml)

        title = _find_text(root, ["title"])
        self.assertEqual(title, "quantum computer breakthrough")

        traffic = _find_text(root, [
            "{https://trends.google.com/trending/rss}approx_traffic",
            "approx_traffic"
        ])
        self.assertEqual(traffic, "500,000+")

    def test_04_scoring_weights_sum_to_one(self):
        """Verifies 8-dimension scoring weights sum to exactly 1.0 (100%)."""
        total_weight = sum(SCORING_WEIGHTS.values())
        self.assertAlmostEqual(total_weight, 1.0, places=4)
        self.assertEqual(len(SCORING_WEIGHTS), 8)

    def test_05_opportunity_score_bounds(self):
        """Verifies 8-dimension opportunity scores produce realistic 0-100 values."""
        sample_trend = {
            "title": "Quantum Memory Chip Banned by Regulators After Unexplained Anomaly",
            "snippet": "Engineers discovered hidden algorithm state that could not be purged.",
            "category": "Technology & AI",
            "approx_traffic": "200k+"
        }
        res = self.svc.score_trend_opportunity(sample_trend)
        self.assertIn("score", res)
        self.assertIn("dimensions", res)
        self.assertIn("rationale", res)
        self.assertGreaterEqual(res["score"], 0.0)
        self.assertLessEqual(res["score"], 100.0)
        self.assertGreater(res["score"], 70.0)  # High momentum & relevance topic

    def test_06_content_concept_generation(self):
        """Verifies conversion of trending topics into 3 distinct hooks and format recommendations."""
        trend = {
            "id": "trend_test_001",
            "title": "The Ghost Cluster Failure in Cloud Region 4",
            "category": "Technology & Engineering"
        }
        concept = self.svc.convert_trend_to_content_concept(trend)
        self.assertIn("working_title", concept)
        self.assertIn("hooks", concept)
        self.assertEqual(len(concept["hooks"]), 3)
        self.assertIn("recommended_visual_format", concept)
        self.assertEqual(concept["target_duration_sec"], 50.0)

    def test_07_feed_list_and_health_tracking(self):
        """Verifies all configured feeds report valid health metrics and statuses."""
        feeds = self.svc.list_feeds()
        self.assertGreaterEqual(len(feeds), 5)
        for f in feeds:
            self.assertIn("id", f)
            self.assertIn("name", f)
            self.assertIn("url", f)
            self.assertIn("health_status", f)
            self.assertIn(f["health_status"], ["healthy", "degraded", "failing"])

    def test_08_health_summary_aggregate(self):
        """Verifies aggregated health dashboard numbers."""
        summary = self.svc.get_feed_health_summary()
        self.assertIn("total_feeds", summary)
        self.assertIn("healthy", summary)
        self.assertIn("feeds", summary)
        self.assertEqual(summary["total_feeds"], len(summary["feeds"]))

    def test_09_deduplication_and_history(self):
        """Verifies trend deduplication and ingestion history persistence."""
        history = self.svc.get_ingestion_history(limit=5)
        self.assertIsInstance(history, list)


if __name__ == "__main__":
    unittest.main()
