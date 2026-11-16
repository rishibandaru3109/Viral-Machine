"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  SearchIcon,
  SparklesIcon,
  ZapIcon,
  RefreshIcon,
  CheckCircleIcon,
  FilmIcon,
  GlobeIcon,
  ActivityIcon,
} from "./Icons";

interface Trend {
  id: string;
  title: string;
  category: string;
  source: string;
  source_url: string;
  snippet: string;
  approx_traffic?: string | null;
  score: number;
  score_breakdown: Record<string, number>;
  rationale: string;
  concept?: {
    working_title: string;
    recommended_niche: string;
    recommended_visual_format: string;
    target_duration_sec: number;
    hooks: string[];
    story_concept: string;
    series_franchise: string;
    originality_note: string;
  };
  discovered_at: string;
}

interface TrendFeed {
  id: string;
  name: string;
  category: string;
  url: string;
  enabled: boolean;
  health_status?: "healthy" | "degraded" | "failing";
  last_successful_fetch?: string | null;
  last_attempted_fetch?: string | null;
  items_retrieved?: number;
  items_accepted?: number;
  error_message?: string | null;
  response_time_ms?: number;
}

export function TrendIntelligenceView({
  showToast,
  onSendToAnimation,
}: {
  showToast?: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onSendToAnimation?: (concept: any) => void;
}) {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [feeds, setFeeds] = useState<TrendFeed[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [selectedTrend, setSelectedTrend] = useState<Trend | null>(null);
  const [showFeedModal, setShowFeedModal] = useState(false);
  const [newFeedName, setNewFeedName] = useState("");
  const [newFeedCat, setNewFeedCat] = useState("Technology & AI");
  const [newFeedUrl, setNewFeedUrl] = useState("");

  const fetchTrends = useCallback(() => {
    setLoading(true);
    fetch(`http://127.0.0.1:8000/api/trends/?category=${categoryFilter}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.trends) {
          setTrends(data.trends);
          if (data.trends.length > 0 && !selectedTrend) {
            setSelectedTrend(data.trends[0]);
          }
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false));

    fetch("http://127.0.0.1:8000/api/trends/feeds")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.feeds) setFeeds(data.feeds);
      })
      .catch(() => {});
  }, [categoryFilter, selectedTrend]);

  useEffect(() => {
    fetchTrends();
  }, [fetchTrends]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/trends/refresh", { method: "POST" });
      if (res.ok) {
        const result = await res.json();
        showToast?.("success", "Trends Refreshed", `Discovered ${result.total_trends} topics across all active feeds.`);
        fetchTrends();
      } else {
        showToast?.("error", "Refresh Failed", "Could not reach discovery feeds.");
      }
    } catch {
      showToast?.("error", "Network Error", "Backend discovery server unavailable.");
    } finally {
      setRefreshing(false);
    }
  };

  const handleAddFeed = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFeedName || !newFeedUrl) return;
    try {
      const res = await fetch("http://127.0.0.1:8000/api/trends/feeds", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newFeedName, category: newFeedCat, url: newFeedUrl }),
      });
      if (res.ok) {
        showToast?.("success", "Feed Added", `Configured '${newFeedName}' for autonomous monitoring.`);
        setShowFeedModal(false);
        setNewFeedName("");
        setNewFeedUrl("");
        fetchTrends();
      }
    } catch {
      showToast?.("error", "Error", "Failed to add feed.");
    }
  };

  const categories = [
    { id: "all", label: "All Categories" },
    { id: "Technology & AI", label: "Technology & AI" },
    { id: "Science & Mysteries", label: "Science & Mysteries" },
    { id: "General & Culture", label: "General & Culture" },
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14]">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-sky-500/20 text-sky-400 border border-sky-500/30">
              AUTONOMOUS INTELLIGENCE
            </span>
            <span className="text-xs text-zinc-400 font-mono">8-DIMENSION OPPORTUNITY SCORING</span>
          </div>
          <h2 className="text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <SparklesIcon className="h-6 w-6 text-sky-400" />
            Trend Intelligence Engine
          </h2>
          <p className="text-sm text-zinc-400 max-w-2xl mt-1">
            Continuously monitors Google Trends daily breakout queries, tech engineering discoveries, and mystery feeds.
            Scores viral opportunity and autonomously formulates 3 distinct opening hooks without paid APIs.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowFeedModal(true)}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-white/[0.05] hover:bg-white/[0.1] text-zinc-300 border border-white/[0.08] transition flex items-center gap-2"
          >
            <GlobeIcon className="h-4 w-4 text-sky-400" />
            Manage Sources ({feeds.length})
          </button>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="px-5 py-2 rounded-xl text-xs font-bold bg-sky-500 hover:bg-sky-400 text-black shadow-lg shadow-sky-500/20 transition flex items-center gap-2 disabled:opacity-50"
          >
            <RefreshIcon className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
            <span>{refreshing ? "Crawling Feeds..." : "Live Refresh"}</span>
          </button>
        </div>
      </div>

      {/* Categories Filter Tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {categories.map((c) => (
          <button
            key={c.id}
            onClick={() => setCategoryFilter(c.id)}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition whitespace-nowrap ${
              categoryFilter === c.id
                ? "bg-sky-500/20 text-sky-300 border border-sky-500/40"
                : "bg-white/[0.03] text-zinc-400 hover:text-white border border-transparent"
            }`}
          >
            {c.label}
          </button>
        ))}
      </div>

      {/* Two Column Layout: Trends List & Concept Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Ranked Trends List */}
        <div className="lg:col-span-7 space-y-3">
          {loading && trends.length === 0 ? (
            <div className="p-8 text-center text-zinc-500 text-sm font-mono border border-white/[0.05] rounded-xl bg-[#0a0b10]">
              Scanning global trend signals...
            </div>
          ) : trends.length === 0 ? (
            <div className="p-8 text-center text-zinc-400 text-sm border border-white/[0.05] rounded-xl bg-[#0a0b10]">
              <p>No trends found in this category.</p>
              <button
                onClick={handleRefresh}
                className="mt-3 px-4 py-1.5 rounded-lg bg-sky-500 text-black text-xs font-bold"
              >
                Trigger Initial Crawl
              </button>
            </div>
          ) : (
            trends.map((t) => (
              <div
                key={t.id}
                onClick={() => setSelectedTrend(t)}
                className={`p-4 rounded-xl border transition cursor-pointer ${
                  selectedTrend?.id === t.id
                    ? "bg-[#101422] border-sky-500/50 shadow-md shadow-sky-500/10"
                    : "bg-[#0c0d14] border-white/[0.06] hover:border-white/[0.15]"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/[0.05] text-zinc-400">
                        {t.category}
                      </span>
                      {t.approx_traffic && (
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                          {t.approx_traffic} searches
                        </span>
                      )}
                    </div>
                    <h3 className="text-base font-bold text-white tracking-tight">{t.title}</h3>
                    <p className="text-xs text-zinc-400 line-clamp-2">{t.snippet}</p>
                  </div>

                  <div className="flex flex-col items-end shrink-0">
                    <div className="flex items-center gap-1">
                      <span className="text-xl font-black font-mono text-sky-400">{t.score}</span>
                      <span className="text-[10px] text-zinc-500 font-mono">/100</span>
                    </div>
                    <span className="text-[10px] font-mono text-zinc-400">OPPORTUNITY</span>
                  </div>
                </div>

                <div className="mt-3 pt-2.5 border-t border-white/[0.04] flex items-center justify-between text-[11px] text-zinc-400 font-mono">
                  <span>Source: {t.source}</span>
                  <span className="text-sky-400/90 hover:underline">
                    {selectedTrend?.id === t.id ? "Inspecting Concept →" : "View Concept"}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Right: Trend-to-Content Concept Details */}
        <div className="lg:col-span-5">
          {selectedTrend ? (
            <div className="sticky top-20 p-6 rounded-2xl border border-sky-500/30 bg-[#0d111d] space-y-5">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-sky-500/20 text-sky-400 border border-sky-500/30">
                  CONTENT OPPORTUNITY
                </span>
                <span className="text-xs font-mono text-zinc-400">Score: {selectedTrend.score}/100</span>
              </div>

              <div>
                <h3 className="text-xl font-black text-white">{selectedTrend.title}</h3>
                <p className="text-xs text-zinc-400 mt-1 italic">{selectedTrend.rationale}</p>
              </div>

              {/* 8-Dimension Breakdown Pill Grid */}
              <div className="p-3.5 rounded-xl bg-black/40 border border-white/[0.06] space-y-2">
                <h4 className="text-[11px] font-mono font-bold text-zinc-300">SCORING DIMENSIONS</h4>
                <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Momentum (20%):</span>
                    <span className="text-sky-400 font-bold">{selectedTrend.score_breakdown?.momentum}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Relevance (15%):</span>
                    <span className="text-sky-400 font-bold">{selectedTrend.score_breakdown?.channel_relevance}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Competition (15%):</span>
                    <span className="text-emerald-400 font-bold">{selectedTrend.score_breakdown?.competition_opportunity}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Retention (10%):</span>
                    <span className="text-sky-400 font-bold">{selectedTrend.score_breakdown?.retention_potential}</span>
                  </div>
                </div>
              </div>

              {/* Generated Hooks */}
              {selectedTrend.concept && (
                <div className="space-y-3">
                  <h4 className="text-xs font-bold text-zinc-200 tracking-wider font-mono">
                    AUTONOMOUS 3-SECOND HOOKS
                  </h4>
                  <div className="space-y-2">
                    {selectedTrend.concept.hooks.map((h, idx) => (
                      <div
                        key={idx}
                        className="p-3 rounded-lg bg-white/[0.03] border border-white/[0.06] text-xs text-zinc-200 flex items-start gap-2.5"
                      >
                        <span className="h-5 w-5 rounded bg-sky-500/20 text-sky-400 font-mono font-bold flex items-center justify-center shrink-0 text-[10px]">
                          0{idx + 1}
                        </span>
                        <span>{h}</span>
                      </div>
                    ))}
                  </div>

                  {/* Production Blueprint Specs */}
                  <div className="p-3.5 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-1.5 text-xs text-zinc-300">
                    <div className="flex justify-between">
                      <span className="text-zinc-400">Recommended Format:</span>
                      <span className="font-mono text-sky-400 font-bold">{selectedTrend.concept.recommended_visual_format}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-zinc-400">Target Duration:</span>
                      <span className="font-mono text-emerald-400 font-bold">50.0 seconds (Standard)</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-zinc-400">Series Universe:</span>
                      <span className="text-zinc-200">{selectedTrend.concept.series_franchise}</span>
                    </div>
                  </div>

                  <button
                    onClick={() => onSendToAnimation?.(selectedTrend.concept)}
                    className="w-full py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-black text-xs font-bold transition shadow-lg shadow-sky-500/20 flex items-center justify-center gap-2"
                  >
                    <FilmIcon className="h-4 w-4" />
                    <span>Send to Programmatic Animation Studio</span>
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="p-12 text-center text-zinc-500 text-xs font-mono border border-white/[0.05] rounded-xl bg-[#0c0d14]">
              Select a trend to inspect its 8-dimension score and hooks.
            </div>
          )}
        </div>
      </div>

      {/* Modal: Feed Sources Manager */}
      {showFeedModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl border border-white/[0.1] bg-[#0d1017] p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <GlobeIcon className="h-5 w-5 text-sky-400" />
                Configured Trend Feeds
              </h3>
              <button
                onClick={() => setShowFeedModal(false)}
                className="text-zinc-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
              {feeds.map((f) => (
                <div
                  key={f.id}
                  className="p-3 rounded-lg bg-white/[0.03] border border-white/[0.06] flex items-center justify-between"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <h4 className="text-xs font-bold text-white">{f.name}</h4>
                      <span className="text-[9px] text-zinc-500 font-mono">({f.category})</span>
                    </div>
                    <p className="text-[10px] text-zinc-400 font-mono truncate max-w-xs">{f.url}</p>
                    {f.last_successful_fetch && (
                      <p className="text-[9px] text-zinc-500 font-mono">
                        Last fetch: {new Date(f.last_successful_fetch).toLocaleTimeString()} • {f.items_accepted ?? 0} items {f.response_time_ms ? `• ${f.response_time_ms.toFixed(0)}ms` : ""}
                      </p>
                    )}
                    {f.error_message && (
                      <p className="text-[9px] text-rose-400 font-mono">{f.error_message}</p>
                    )}
                  </div>
                  <div>
                    {!f.enabled ? (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-zinc-500/20 text-zinc-400">
                        DISABLED
                      </span>
                    ) : f.health_status === "healthy" ? (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300">
                        HEALTHY
                      </span>
                    ) : f.health_status === "degraded" ? (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">
                        DEGRADED
                      </span>
                    ) : (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-rose-500/20 text-rose-300">
                        FAILING
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Add New Feed Form */}
            <form onSubmit={handleAddFeed} className="space-y-3 pt-3 border-t border-white/[0.06]">
              <h4 className="text-xs font-bold text-zinc-300">Add New Feed Source</h4>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Feed Name"
                  value={newFeedName}
                  onChange={(e) => setNewFeedName(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/[0.08] text-xs text-white"
                  required
                />
                <select
                  value={newFeedCat}
                  onChange={(e) => setNewFeedCat(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/[0.08] text-xs text-white"
                >
                  <option value="Technology & AI">Technology & AI</option>
                  <option value="Science & Mysteries">Science & Mysteries</option>
                  <option value="General & Culture">General & Culture</option>
                  <option value="Gaming">Gaming</option>
                </select>
              </div>
              <input
                type="url"
                placeholder="https://example.com/rss.xml"
                value={newFeedUrl}
                onChange={(e) => setNewFeedUrl(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/[0.08] text-xs text-white"
                required
              />
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowFeedModal(false)}
                  className="px-3 py-1.5 rounded-lg bg-white/[0.05] text-xs text-zinc-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-lg bg-sky-500 text-black text-xs font-bold"
                >
                  Save Feed
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
