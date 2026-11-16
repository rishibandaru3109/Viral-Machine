"""Autonomous Trend Intelligence Engine for VIRAL MACHINE 2.0.

Provides multi-source discovery, persistence, 8-dimension opportunity scoring,
per-source health diagnostics, and trend-to-content idea conversion:
- Google Trends daily RSS feeds (zero cost, legal)
- Multi-niche RSS/Atom feeds (Hacker News, Ars Technica, ScienceDaily, Tech)
- Per-source health tracking (healthy, degraded, failing, last successful fetch, latency)
- Bounded network retrieval with retry, backoff, and timeout guards
- HTML unescaping, clean date/timezone normalization (RFC 2822 / ISO 8601 to UTC)
- Persistent trend database with historical score velocity tracking
- Persistent feed ingestion audit history
- 8-dimension opportunity scoring system
- Autonomous conversion of high-ranking trends into original hooks and narrative concepts
"""

import email.utils
import hashlib
import html
import json
import logging
import os
import re
import socket
import ssl
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("viral_machine.trend_intelligence")

STORAGE_DIR = Path(__file__).parent.parent / "storage"
TRENDS_DB_FILE = STORAGE_DIR / "trends_database.json"
TREND_FEEDS_FILE = STORAGE_DIR / "trend_feeds.json"
FEED_HISTORY_FILE = STORAGE_DIR / "feed_ingestion_history.json"

DEFAULT_FEEDS = [
    {
        "id": "feed_hn",
        "name": "Hacker News Top",
        "category": "Technology & AI",
        "url": "https://news.ycombinator.com/rss",
        "enabled": True,
        "health_status": "healthy",
        "last_attempted_fetch": None,
        "last_successful_fetch": None,
        "items_retrieved": 0,
        "items_accepted": 0,
        "error_message": None,
        "response_time_ms": 0.0,
        "consecutive_failures": 0
    },
    {
        "id": "feed_google_trends_us",
        "name": "Google Daily Trends (US)",
        "category": "General & Culture",
        "url": "https://trends.google.com/trending/rss?geo=US",
        "enabled": True,
        "health_status": "healthy",
        "last_attempted_fetch": None,
        "last_successful_fetch": None,
        "items_retrieved": 0,
        "items_accepted": 0,
        "error_message": None,
        "response_time_ms": 0.0,
        "consecutive_failures": 0
    },
    {
        "id": "feed_google_trends_in",
        "name": "Google Daily Trends (India)",
        "category": "General & Culture",
        "url": "https://trends.google.com/trending/rss?geo=IN",
        "enabled": True,
        "health_status": "healthy",
        "last_attempted_fetch": None,
        "last_successful_fetch": None,
        "items_retrieved": 0,
        "items_accepted": 0,
        "error_message": None,
        "response_time_ms": 0.0,
        "consecutive_failures": 0
    },
    {
        "id": "feed_ars_technica",
        "name": "Ars Technica",
        "category": "Technology & Engineering",
        "url": "https://feeds.arstechnica.com/arstechnica/index",
        "enabled": True,
        "health_status": "healthy",
        "last_attempted_fetch": None,
        "last_successful_fetch": None,
        "items_retrieved": 0,
        "items_accepted": 0,
        "error_message": None,
        "response_time_ms": 0.0,
        "consecutive_failures": 0
    },
    {
        "id": "feed_science_daily",
        "name": "ScienceDaily Mind & Brain",
        "category": "Science & Mysteries",
        "url": "https://www.sciencedaily.com/rss/mind_brain.xml",
        "enabled": True,
        "health_status": "healthy",
        "last_attempted_fetch": None,
        "last_successful_fetch": None,
        "items_retrieved": 0,
        "items_accepted": 0,
        "error_message": None,
        "response_time_ms": 0.0,
        "consecutive_failures": 0
    }
]

# Configurable 8-Dimension Weights
SCORING_WEIGHTS = {
    "momentum": 0.20,
    "audience_interest": 0.15,
    "competition_opportunity": 0.15,
    "channel_relevance": 0.15,
    "originality_potential": 0.15,
    "retention_potential": 0.10,
    "production_feasibility": 0.05,
    "series_potential": 0.05,
}

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 ViralMachine/2.0"


def _find_element(parent: ET.Element, tags: List[str]) -> Optional[ET.Element]:
    """Safely finds the first existing child element without Python truthiness bugs."""
    for tag in tags:
        elem = parent.find(tag)
        if elem is not None:
            return elem
    return None


def _find_text(parent: ET.Element, tags: List[str]) -> str:
    """Safely extracts stripped, unescaped text from the first existing child element."""
    elem = _find_element(parent, tags)
    if elem is not None and elem.text:
        return html.unescape(elem.text.strip())
    return ""


def _extract_link(parent: ET.Element) -> str:
    """Extracts URL from either RSS 2.0 <link>URL</link> or Atom <link href='URL' />."""
    l_elem = _find_element(parent, ["link", "{http://www.w3.org/2005/Atom}link"])
    if l_elem is not None:
        href = l_elem.attrib.get("href")
        if href:
            return href.strip()
        if l_elem.text:
            return l_elem.text.strip()
    return ""


def _parse_pub_date(date_str: str) -> str:
    """Normalizes RFC 2822 or ISO 8601 publication timestamps into standard UTC ISO strings."""
    if not date_str:
        return datetime.now(timezone.utc).isoformat()
    try:
        dt = email.utils.parsedate_to_datetime(date_str)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        iso_clean = date_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_clean)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


class TrendIntelligenceService:
    """Discovers, scores, stores, and converts real-time trends into viral content opportunities."""

    def __init__(self):
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        self._ensure_storage()

    def _ensure_storage(self):
        if not TREND_FEEDS_FILE.exists():
            TREND_FEEDS_FILE.write_text(json.dumps(DEFAULT_FEEDS, indent=2), encoding="utf-8")
        if not TRENDS_DB_FILE.exists():
            TRENDS_DB_FILE.write_text(json.dumps([], indent=2), encoding="utf-8")
        if not FEED_HISTORY_FILE.exists():
            FEED_HISTORY_FILE.write_text(json.dumps([], indent=2), encoding="utf-8")

    def list_feeds(self) -> List[Dict[str, Any]]:
        """Lists all configured RSS and trend discovery sources with live health status."""
        if TREND_FEEDS_FILE.exists():
            try:
                feeds = json.loads(TREND_FEEDS_FILE.read_text(encoding="utf-8"))
                # Ensure all health keys exist
                for f in feeds:
                    f.setdefault("health_status", "healthy")
                    f.setdefault("last_attempted_fetch", None)
                    f.setdefault("last_successful_fetch", None)
                    f.setdefault("items_retrieved", 0)
                    f.setdefault("items_accepted", 0)
                    f.setdefault("error_message", None)
                    f.setdefault("response_time_ms", 0.0)
                    f.setdefault("consecutive_failures", 0)
                return feeds
            except Exception:
                return DEFAULT_FEEDS
        return DEFAULT_FEEDS

    def _save_feeds(self, feeds: List[Dict[str, Any]]):
        TREND_FEEDS_FILE.write_text(json.dumps(feeds, indent=2, ensure_ascii=False), encoding="utf-8")

    def add_feed(self, name: str, category: str, url: str) -> Dict[str, Any]:
        """Adds a new configurable RSS/Atom feed source."""
        feeds = self.list_feeds()
        feed_id = f"feed_{hashlib.md5(url.encode()).hexdigest()[:8]}"
        new_feed = {
            "id": feed_id,
            "name": name,
            "category": category,
            "url": url,
            "enabled": True,
            "health_status": "healthy",
            "last_attempted_fetch": None,
            "last_successful_fetch": None,
            "items_retrieved": 0,
            "items_accepted": 0,
            "error_message": None,
            "response_time_ms": 0.0,
            "consecutive_failures": 0
        }
        feeds.append(new_feed)
        self._save_feeds(feeds)
        return new_feed

    def toggle_feed(self, feed_id: str, enabled: bool) -> Optional[Dict[str, Any]]:
        """Enables or disables a trend source feed."""
        feeds = self.list_feeds()
        target = None
        for f in feeds:
            if f.get("id") == feed_id:
                f["enabled"] = enabled
                target = f
                break
        if target:
            self._save_feeds(feeds)
        return target

    def _load_trends(self) -> List[Dict[str, Any]]:
        if TRENDS_DB_FILE.exists():
            try:
                return json.loads(TRENDS_DB_FILE.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def _save_trends(self, trends: List[Dict[str, Any]]):
        TRENDS_DB_FILE.write_text(json.dumps(trends, indent=2, ensure_ascii=False), encoding="utf-8")

    def _append_ingestion_history(self, record: Dict[str, Any]):
        """Appends a timestamped crawl audit record to persistent history."""
        try:
            history = []
            if FEED_HISTORY_FILE.exists():
                try:
                    history = json.loads(FEED_HISTORY_FILE.read_text(encoding="utf-8"))
                except Exception:
                    history = []
            history.insert(0, record)
            # Keep latest 50 history entries
            history = history[:50]
            FEED_HISTORY_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Could not write ingestion history: {e}")

    def get_ingestion_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Returns recent trend crawl history records."""
        if FEED_HISTORY_FILE.exists():
            try:
                data = json.loads(FEED_HISTORY_FILE.read_text(encoding="utf-8"))
                return data[:limit]
            except Exception:
                return []
        return []

    def fetch_rss_trends(self, feed: Dict[str, Any], max_items: int = 25) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Parses an RSS or Atom feed with robust network retries, bounded timeout,
        clean ElementTree child extraction, timezone normalization, and health tracking.
        """
        items: List[Dict[str, Any]] = []
        url = feed.get("url", "")
        feed_id = feed.get("id", "unknown")
        feed_name = feed.get("name", "Unknown Feed")
        now_iso = datetime.now(timezone.utc).isoformat()

        health_update = {
            "last_attempted_fetch": now_iso,
            "response_time_ms": 0.0,
            "items_retrieved": 0,
            "items_accepted": 0,
            "error_message": None
        }

        if not url:
            health_update["health_status"] = "failing"
            health_update["error_message"] = "Feed URL is empty"
            health_update["consecutive_failures"] = feed.get("consecutive_failures", 0) + 1
            return items, health_update

        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT}
        )

        content = None
        last_err = None
        t0 = time.time()

        # Up to 2 attempts with 1-second backoff
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=10) as response:
                    content = response.read()
                    break
            except Exception as e:
                last_err = e
                time.sleep(1.0)

        elapsed_ms = round((time.time() - t0) * 1000, 2)
        health_update["response_time_ms"] = elapsed_ms

        if content is None:
            err_str = f"Network fetch failed after 2 attempts: {last_err}"
            logger.warning(f"Feed '{feed_name}' ({feed_id}) error: {err_str}")
            health_update["health_status"] = "failing"
            health_update["error_message"] = err_str
            health_update["consecutive_failures"] = feed.get("consecutive_failures", 0) + 1
            return items, health_update

        # Parse XML (RSS 2.0 or Atom)
        try:
            root = ET.fromstring(content)
            channel = root.find("channel")
            if channel is not None:
                xml_items = channel.findall("item")
            else:
                xml_items = root.findall("{http://www.w3.org/2005/Atom}entry")
                if not xml_items:
                    xml_items = root.findall("entry") or root.findall(".//item")

            health_update["items_retrieved"] = len(xml_items)

            for x_item in xml_items[:max_items]:
                # Title
                title = _find_text(x_item, ["title", "{http://www.w3.org/2005/Atom}title"])
                if not title:
                    continue

                # Link
                link = _extract_link(x_item)

                # Description / Snippet
                desc_raw = _find_text(x_item, [
                    "description",
                    "{http://www.w3.org/2005/Atom}summary",
                    "{http://www.w3.org/2005/Atom}content"
                ])
                desc_clean = re.sub(r"<[^>]+>", "", desc_raw).strip()[:350]

                # Publication Date
                pub_raw = _find_text(x_item, [
                    "pubDate",
                    "{http://www.w3.org/2005/Atom}published",
                    "{http://www.w3.org/2005/Atom}updated",
                    "{http://purl.org/dc/elements/1.1/}date"
                ])
                pub_date_iso = _parse_pub_date(pub_raw)

                # Google Trends traffic attribute if present
                traffic = _find_text(x_item, [
                    "{https://trends.google.com/trending/rss}approx_traffic",
                    "{https://trends.google.com/trends/trendingsearches/daily/rss}approx_traffic",
                    "approx_traffic"
                ]) or None

                t_id = f"trend_{hashlib.md5(title.lower().strip().encode()).hexdigest()[:10]}"
                items.append({
                    "id": t_id,
                    "title": title,
                    "category": feed.get("category", "General"),
                    "source": feed_name,
                    "source_url": link,
                    "snippet": desc_clean,
                    "approx_traffic": traffic,
                    "published_at": pub_date_iso,
                    "discovered_at": now_iso
                })

            health_update["items_accepted"] = len(items)
            health_update["last_successful_fetch"] = now_iso
            health_update["health_status"] = "healthy" if len(items) > 0 else "degraded"
            health_update["consecutive_failures"] = 0
            health_update["error_message"] = None if len(items) > 0 else "Feed returned XML with 0 extractable items"
            return items, health_update

        except Exception as e:
            err_str = f"XML parse error: {e}"
            logger.warning(f"Feed '{feed_name}' XML parse error: {err_str}")
            health_update["health_status"] = "failing"
            health_update["error_message"] = err_str
            health_update["consecutive_failures"] = feed.get("consecutive_failures", 0) + 1
            return items, health_update

    def score_trend_opportunity(self, trend: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculates an 8-dimension weighted opportunity score (0–100):
        1. Momentum (20%): Search volume indicators, breakout spikes
        2. Audience Interest (15%): Universal curiosity and emotional hooks
        3. Competition Opportunity (15%): Low saturation vs fresh angle
        4. Channel Relevance (15%): Alignment with Hit-Verse (mysteries, tech, paradoxes)
        5. Originality Potential (15%): Narrative spinability without copying
        6. Retention Potential (10%): Ability to maintain curiosity for 50s
        7. Production Feasibility (5%): Visual assets available (Minecraft, 2D anim, remote)
        8. Series Potential (5%): Universe / multi-part franchise capability
        """
        title = trend.get("title", "").lower()
        snippet = trend.get("snippet", "").lower()
        cat = trend.get("category", "").lower()
        full_text = f"{title} {snippet} {cat}"

        # 1. Momentum Score (0-100)
        momentum = 65.0
        if trend.get("approx_traffic"):
            traf_str = str(trend["approx_traffic"]).lower()
            if "m+" in traf_str or "1,000,000" in traf_str:
                momentum = 98.0
            elif "500k+" in traf_str or "200k+" in traf_str:
                momentum = 92.0
            elif "100k+" in traf_str or "50k+" in traf_str:
                momentum = 85.0
            else:
                momentum = 75.0
        elif any(k in full_text for k in ["breaking", "spikes", "surges", "explodes", "record"]):
            momentum = 88.0

        # 2. Audience Interest (0-100)
        interest_kws = ["secret", "paradox", "quantum", "mystery", "banned", "discovery", "warning", "failure", "cost", "collapse", "crisis", "anomaly"]
        interest_hits = sum(1 for k in interest_kws if k in full_text)
        audience_interest = min(95.0, 60.0 + interest_hits * 10.0)

        # 3. Competition Opportunity (0-100)
        high_sat = any(k in full_text for k in ["football", "cricket", "hollywood", "box office", "celebrity"])
        competition = 45.0 if high_sat else 85.0

        # 4. Channel Relevance (0-100) - Hit-Verse focuses on tech, engineering, paradoxes, dark mysteries
        rel_kws = ["ai", "vram", "gpu", "compiler", "paradox", "simulator", "space", "deep sea", "subway", "unsolved", "algorithm", "glitch", "code", "brain", "neuro"]
        rel_hits = sum(1 for k in rel_kws if k in full_text)
        channel_relevance = min(98.0, 50.0 + rel_hits * 16.0)

        # 5. Originality Potential (0-100)
        originality = 82.0

        # 6. Retention Potential (0-100)
        retention = 84.0 if any(k in full_text for k in ["why", "how", "what if", "hidden", "impossible", "real reason", "truth"]) else 72.0

        # 7. Production Feasibility (0-100)
        feasibility = 95.0  # Procedural 2D animation, Minecraft parkour, and remote footage ready

        # 8. Series Potential (0-100)
        series_pot = 88.0 if any(k in full_text for k in ["part", "saga", "universe", "case", "file", "archive"]) else 75.0

        # Weighted calculation
        composite = (
            momentum * SCORING_WEIGHTS["momentum"]
            + audience_interest * SCORING_WEIGHTS["audience_interest"]
            + competition * SCORING_WEIGHTS["competition_opportunity"]
            + channel_relevance * SCORING_WEIGHTS["channel_relevance"]
            + originality * SCORING_WEIGHTS["originality_potential"]
            + retention * SCORING_WEIGHTS["retention_potential"]
            + feasibility * SCORING_WEIGHTS["production_feasibility"]
            + series_pot * SCORING_WEIGHTS["series_potential"]
        )
        composite = round(composite, 1)

        # Explainable rationale
        reasons = []
        if channel_relevance >= 80:
            reasons.append("High alignment with Hit-Verse channel themes.")
        if momentum >= 85:
            reasons.append(f"Strong breakout momentum ({trend.get('approx_traffic') or 'Surging searches'}).")
        if competition >= 80:
            reasons.append("Low competitor saturation; fresh narrative angle.")
        if not reasons:
            reasons.append("Solid evergreen topic with steady audience curiosity.")

        return {
            "score": composite,
            "dimensions": {
                "momentum": momentum,
                "audience_interest": audience_interest,
                "competition_opportunity": competition,
                "channel_relevance": channel_relevance,
                "originality_potential": originality,
                "retention_potential": retention,
                "production_feasibility": feasibility,
                "series_potential": series_pot
            },
            "rationale": " ".join(reasons)
        }

    def convert_trend_to_content_concept(self, trend: Dict[str, Any]) -> Dict[str, Any]:
        """Translates a trending topic into original video concepts, 3 hooks, and format recommendations."""
        title = trend.get("title", "")
        t_low = title.lower()

        # Generate 3 distinct hooks
        hook_1 = f"Nobody was supposed to discover what was hidden inside {title[:50]}."
        hook_2 = f"If you think you understand {title[:40]}, look at what happened at midnight."
        hook_3 = f"This one single detail about {title[:40]} cost millions... and ruined everything."

        # Recommend visual format
        if any(k in t_low for k in ["quantum", "code", "ai", "cloud", "engineer", "memory", "chip", "brain", "neuro"]):
            rec_format = "cinematic_2d_animation"
            niche = "tech_explainers"
        elif any(k in t_low for k in ["space", "ocean", "vault", "monster", "shadow", "mirror", "mystery", "unsolved"]):
            rec_format = "cinematic_2d_animation"
            niche = "paranormal_mysteries"
        else:
            rec_format = "minecraft_parkour_60fps"
            niche = "viral_stories"

        return {
            "trend_id": trend.get("id"),
            "working_title": f"The Untold Truth Behind {title[:45]}",
            "recommended_niche": niche,
            "recommended_visual_format": rec_format,
            "target_duration_sec": 50.0,
            "hooks": [hook_1, hook_2, hook_3],
            "story_concept": f"A fast-paced 50-second deep dive investigating the hidden mechanics, unexpected consequences, and critical turning points of {title}.",
            "series_franchise": f"Files of the Unknown: {title[:25]}",
            "originality_note": "Focus on root causes and unseen human decisions rather than summarizing headlines."
        }

    def discover_and_refresh_trends(self) -> Dict[str, Any]:
        """Crawls all active feeds, extracts topics, scores them, and updates the persistent database."""
        feeds = self.list_feeds()
        enabled_feeds = [f for f in feeds if f.get("enabled", True)]
        existing_trends = {t["id"]: t for t in self._load_trends()}

        new_count = 0
        updated_count = 0
        feed_reports = []

        for f in enabled_feeds:
            items, health = self.fetch_rss_trends(f, max_items=25)

            # Update feed health attributes
            f.update(health)
            feed_reports.append({
                "feed_id": f.get("id"),
                "name": f.get("name"),
                "status": f.get("health_status"),
                "retrieved": health["items_retrieved"],
                "accepted": health["items_accepted"],
                "latency_ms": health["response_time_ms"],
                "error": health["error_message"]
            })

            for it in items:
                t_id = it["id"]
                score_data = self.score_trend_opportunity(it)
                concept_data = self.convert_trend_to_content_concept(it)

                if t_id not in existing_trends:
                    record = {
                        **it,
                        "score": score_data["score"],
                        "score_breakdown": score_data["dimensions"],
                        "rationale": score_data["rationale"],
                        "concept": concept_data,
                        "status": "active",
                        "history": [
                            {"timestamp": datetime.now(timezone.utc).isoformat(), "score": score_data["score"]}
                        ]
                    }
                    existing_trends[t_id] = record
                    new_count += 1
                else:
                    existing_trends[t_id]["score"] = score_data["score"]
                    existing_trends[t_id]["score_breakdown"] = score_data["dimensions"]
                    existing_trends[t_id]["rationale"] = score_data["rationale"]
                    existing_trends[t_id]["approx_traffic"] = it.get("approx_traffic") or existing_trends[t_id].get("approx_traffic")
                    existing_trends[t_id]["history"].append(
                        {"timestamp": datetime.now(timezone.utc).isoformat(), "score": score_data["score"]}
                    )
                    existing_trends[t_id]["history"] = existing_trends[t_id]["history"][-15:]
                    updated_count += 1

        # Save updated feed health status
        self._save_feeds(feeds)

        # Sort by score descending and persist
        sorted_trends = sorted(existing_trends.values(), key=lambda x: x.get("score", 0), reverse=True)
        self._save_trends(sorted_trends)

        # Audit history record
        audit_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "feeds_crawled": len(enabled_feeds),
            "feeds_healthy": sum(1 for r in feed_reports if r["status"] == "healthy"),
            "new_trends_added": new_count,
            "trends_updated": updated_count,
            "total_active_trends": len(sorted_trends),
            "feed_details": feed_reports
        }
        self._append_ingestion_history(audit_entry)

        return {
            "status": "success",
            "total_trends": len(sorted_trends),
            "new_trends_added": new_count,
            "trends_updated": updated_count,
            "feeds_crawled": len(enabled_feeds),
            "feeds_healthy": audit_entry["feeds_healthy"],
            "top_trend": sorted_trends[0]["title"] if sorted_trends else None,
            "feed_statuses": feed_reports
        }

    def list_ranked_trends(
        self,
        category: Optional[str] = None,
        min_score: float = 0.0,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Returns ranked trends filtered by category and minimum score threshold."""
        trends = self._load_trends()
        if category and category != "all":
            trends = [t for t in trends if t.get("category") == category]
        if min_score > 0.0:
            trends = [t for t in trends if t.get("score", 0) >= min_score]
        return trends[:limit]

    def get_feed_health_summary(self) -> Dict[str, Any]:
        """Provides an aggregated health dashboard of all ingestion feeds."""
        feeds = self.list_feeds()
        healthy = sum(1 for f in feeds if f.get("health_status") == "healthy" and f.get("enabled", True))
        degraded = sum(1 for f in feeds if f.get("health_status") == "degraded" and f.get("enabled", True))
        failing = sum(1 for f in feeds if f.get("health_status") == "failing" and f.get("enabled", True))
        disabled = sum(1 for f in feeds if not f.get("enabled", True))
        recent_history = self.get_ingestion_history(limit=1)
        last_crawl = recent_history[0]["timestamp"] if recent_history else None

        return {
            "total_feeds": len(feeds),
            "enabled_feeds": len(feeds) - disabled,
            "healthy": healthy,
            "degraded": degraded,
            "failing": failing,
            "disabled": disabled,
            "last_crawl_timestamp": last_crawl,
            "feeds": feeds
        }


_trend_service_instance: Optional[TrendIntelligenceService] = None


def get_trend_intelligence_service() -> TrendIntelligenceService:
    """Singleton getter for TrendIntelligenceService."""
    global _trend_service_instance
    if _trend_service_instance is None:
        _trend_service_instance = TrendIntelligenceService()
    return _trend_service_instance
