"use client";

import React, { useState, useEffect, useCallback } from "react";
import { SpinnerIcon, CheckIcon, CopyIcon } from "./Icons";

export type RemoteSource = {
  source_id: string;
  video_id: string;
  video_title: string;
  original_url: string;
  platform: string;
  creator: string;
  creator_url?: string;
  category: string;
  duration: number;
  resolution: string;
  width?: number;
  height?: number;
  aspect_ratio: string;
  license_type: string;
  license_url?: string;
  license_evidence: string;
  commercial_use: boolean;
  modification_allowed: boolean;
  download_allowed: boolean;
  attribution_required: boolean;
  attribution_text: string;
  source_status: "AUTHORIZED" | "UNVERIFIED" | "RESTRICTED" | "REJECTED" | "UNAVAILABLE";
  download_status: "NOT_DOWNLOADED" | "DOWNLOADING" | "CACHED" | "FAILED" | "EXPIRED";
  cache_path?: string | null;
  file_hash?: string | null;
  file_size_bytes?: number | null;
  import_date: string;
  last_verification_date: string;
  active_jobs?: string[];
  usage_history?: Array<{
    job_id: string;
    timestamp: string;
    start: number;
    end: number;
    duration: number;
  }>;
};

export type RemoteOverview = {
  total_sources: number;
  authorized_sources: number;
  unverified_sources: number;
  restricted_sources: number;
  unavailable_sources: number;
  cached_sources: number;
  cache: {
    cache_dir: string;
    total_bytes: number;
    total_mb: number;
    total_gb: number;
    max_cache_gb: number;
    usage_percent: number;
    file_count: number;
    files: Array<{
      filename: string;
      size_mb: number;
      source_id?: string;
      title?: string;
      active_jobs?: string[];
    }>;
  };
  categories: Record<
    string,
    {
      id: string;
      label: string;
      icon: string;
      total: number;
      authorized: number;
      unverified: number;
      cached: number;
      total_duration: number;
    }
  >;
};

type RemoteFootageViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
};

const CATEGORIES = [
  { id: "all", label: "All Categories", icon: "🌐" },
  { id: "minecraft", label: "Minecraft", icon: "⛏️" },
  { id: "subway_surfers", label: "Subway Surfers", icon: "🛹" },
  { id: "gta", label: "GTA", icon: "🚗" },
  { id: "satisfying", label: "Satisfying", icon: "✨" },
  { id: "cooking", label: "Cooking", icon: "🍳" },
  { id: "nature", label: "Nature", icon: "🌿" },
  { id: "horror", label: "Horror", icon: "🕯️" },
  { id: "miscellaneous", label: "Miscellaneous", icon: "🌀" },
];

export function RemoteFootageView({ onShowToast }: RemoteFootageViewProps) {
  const [loading, setLoading] = useState<boolean>(true);
  const [overview, setOverview] = useState<RemoteOverview | null>(null);
  const [sources, setSources] = useState<RemoteSource[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [selectedStatus, setSelectedStatus] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [inspectSource, setInspectSource] = useState<RemoteSource | null>(null);
  const [actionInProgress, setActionInProgress] = useState<string | null>(null);
  const [cleaningCache, setCleaningCache] = useState<boolean>(false);

  const fetchData = useCallback(async () => {
    try {
      const [ovRes, srcRes] = await Promise.all([
        fetch("http://127.0.0.1:8000/api/footage/remote/overview"),
        fetch("http://127.0.0.1:8000/api/footage/remote/sources"),
      ]);

      if (ovRes.ok && srcRes.ok) {
        const ovJson = await ovRes.json();
        const srcJson = await srcRes.json();
        setOverview(ovJson);
        setSources(srcJson.sources || []);
      }
    } catch {
      onShowToast("error", "Connection Error", "Failed to load Remote Footage Library data.");
    } finally {
      setLoading(false);
    }
  }, [onShowToast]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleAuthorize = async (sourceId: string) => {
    setActionInProgress(sourceId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/footage/remote/sources/${sourceId}/authorize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          evidence: "Authorized by administrator in VIRAL MACHINE governance console",
          commercial_use: true,
        }),
      });
      if (!res.ok) throw new Error("Authorization failed");
      onShowToast("success", "Source Authorized", `Source ${sourceId} is now cleared for production.`);
      await fetchData();
      if (inspectSource && inspectSource.source_id === sourceId) {
        const updated = await (await fetch(`http://127.0.0.1:8000/api/footage/remote/sources/${sourceId}`)).json();
        setInspectSource(updated);
      }
    } catch {
      onShowToast("error", "Error", "Could not authorize source.");
    } finally {
      setActionInProgress(null);
    }
  };

  const handleRecheck = async (sourceId: string) => {
    setActionInProgress(sourceId);
    onShowToast("info", "Rechecking Rights", "Querying platform metadata & license headers...");
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/footage/remote/sources/${sourceId}/recheck`, {
        method: "POST",
      });
      if (!res.ok) throw new Error("Recheck failed");
      const data = await res.json();
      onShowToast("success", "Recheck Complete", `Status: ${data.status}`);
      await fetchData();
    } catch {
      onShowToast("error", "Recheck Failed", "Could not verify source online.");
    } finally {
      setActionInProgress(null);
    }
  };

  const handleTestDownload = async (sourceId: string) => {
    setActionInProgress(sourceId);
    onShowToast("info", "Downloading to Cache", "Fetching authorized vertical footage slice...");
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/footage/remote/sources/${sourceId}/download`, {
        method: "POST",
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Download failed");
      }
      onShowToast("success", "Cached Successfully", "Source downloaded into temporary LRU cache.");
      await fetchData();
    } catch (e: any) {
      onShowToast("error", "Download Blocked / Failed", e.message || "Failed to download.");
    } finally {
      setActionInProgress(null);
    }
  };

  const handleRemove = async (sourceId: string) => {
    if (!confirm(`Remove reference for "${sourceId}" from catalog?\nNote: Original video and cached files will NOT be deleted.`)) {
      return;
    }
    setActionInProgress(sourceId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/footage/remote/sources/${sourceId}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Remove failed");
      onShowToast("info", "Reference Removed", "Source reference removed from remote library.");
      if (inspectSource?.source_id === sourceId) setInspectSource(null);
      await fetchData();
    } catch {
      onShowToast("error", "Error", "Failed to remove reference.");
    } finally {
      setActionInProgress(null);
    }
  };

  const handleCleanCache = async (forceAll: boolean = false) => {
    setCleaningCache(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/footage/remote/cache/clean", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force_all_unused: forceAll }),
      });
      if (!res.ok) throw new Error("Clean failed");
      const result = await res.json();
      onShowToast("success", "Cache Cleaned", `Freed ${result.freed_mb || 0} MB (${result.evicted_files?.length || 0} files).`);
      await fetchData();
    } catch {
      onShowToast("error", "Cleanup Failed", "Could not clean temporary download cache.");
    } finally {
      setCleaningCache(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center gap-3">
        <SpinnerIcon className="h-8 w-8 text-cyan-400 animate-spin" />
        <p className="text-xs text-zinc-400">Loading Remote Footage Library catalog...</p>
      </div>
    );
  }

  // Filter sources
  const filteredSources = sources.filter((s) => {
    if (selectedCategory !== "all" && s.category.toLowerCase() !== selectedCategory.toLowerCase()) {
      return false;
    }
    if (selectedStatus !== "all") {
      if (selectedStatus === "cached" && s.download_status !== "CACHED") return false;
      if (selectedStatus !== "cached" && s.source_status !== selectedStatus) return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      return (
        s.video_title.toLowerCase().includes(q) ||
        s.creator.toLowerCase().includes(q) ||
        s.source_id.toLowerCase().includes(q)
      );
    }
    return true;
  });

  const cache = overview?.cache;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span>☁️</span> Remote Footage Library
          </h1>
          <p className="text-xs text-zinc-400">
            On-demand reference catalog for short-form background footage. Clips are downloaded only when requested by production jobs and stored in a temporary 5GB LRU cache.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleCleanCache(false)}
            disabled={cleaningCache}
            className="flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800/80 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-zinc-600 hover:bg-zinc-700 transition"
          >
            {cleaningCache ? <SpinnerIcon className="h-3.5 w-3.5 animate-spin" /> : "🧹"}
            <span>Clean Cache</span>
          </button>
          <button
            onClick={fetchData}
            className="flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-cyan-500 transition"
          >
            <span>↻</span> Refresh
          </button>
        </div>
      </div>

      {/* Overview Stat Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
          <p className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">Total Sources</p>
          <p className="mt-1 text-2xl font-bold text-white">{overview?.total_sources || 0}</p>
          <p className="mt-0.5 text-[11px] text-zinc-500">Catalog references</p>
        </div>

        <div className="rounded-xl border border-emerald-900/50 bg-emerald-950/20 p-4">
          <p className="text-[11px] font-medium text-emerald-400 uppercase tracking-wider">Authorized</p>
          <p className="mt-1 text-2xl font-bold text-emerald-300">{overview?.authorized_sources || 0}</p>
          <p className="mt-0.5 text-[11px] text-emerald-500">Commercial reuse cleared</p>
        </div>

        <div className="rounded-xl border border-amber-900/50 bg-amber-950/20 p-4">
          <p className="text-[11px] font-medium text-amber-400 uppercase tracking-wider">Unverified</p>
          <p className="mt-1 text-2xl font-bold text-amber-300">{overview?.unverified_sources || 0}</p>
          <p className="mt-0.5 text-[11px] text-amber-500">Blocked from auto-download</p>
        </div>

        <div className="rounded-xl border border-rose-900/50 bg-rose-950/20 p-4">
          <p className="text-[11px] font-medium text-rose-400 uppercase tracking-wider">Unavailable</p>
          <p className="mt-1 text-2xl font-bold text-rose-300">{overview?.unavailable_sources || 0}</p>
          <p className="mt-0.5 text-[11px] text-rose-500">Private / Removed</p>
        </div>

        <div className="rounded-xl border border-cyan-900/50 bg-cyan-950/20 p-4">
          <p className="text-[11px] font-medium text-cyan-400 uppercase tracking-wider">Cached</p>
          <p className="mt-1 text-2xl font-bold text-cyan-300">{overview?.cached_sources || 0}</p>
          <p className="mt-0.5 text-[11px] text-cyan-500">Ready for instant slice</p>
        </div>

        <div className="rounded-xl border border-violet-900/50 bg-violet-950/20 p-4">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-medium text-violet-400 uppercase tracking-wider">Cache Used</p>
            <span className="text-[10px] text-violet-300 font-mono">{cache?.usage_percent || 0}%</span>
          </div>
          <p className="mt-1 text-xl font-bold text-violet-300">
            {cache?.total_gb || 0} <span className="text-xs text-violet-400 font-normal">/ {cache?.max_cache_gb || 5} GB</span>
          </p>
          <div className="mt-2 h-1.5 w-full rounded-full bg-zinc-800 overflow-hidden">
            <div
              className="h-full bg-violet-500 rounded-full transition-all"
              style={{ width: `${Math.min(cache?.usage_percent || 0, 100)}%` }}
            />
          </div>
        </div>
      </div>

      {/* Unverified Governance Notice */}
      {(overview?.unverified_sources || 0) > 0 && (
        <div className="rounded-xl border border-amber-800/60 bg-amber-950/30 p-4 flex items-start gap-3">
          <span className="text-xl">⚠️</span>
          <div className="text-xs text-amber-200/90 leading-relaxed">
            <strong className="text-amber-100 font-semibold">Strict ₹0 Copyright & Licensing Policy:</strong>{" "}
            {overview?.unverified_sources} sources (e.g. Subway Surfers gameplay captures) carry Standard YouTube licenses or lack verified commercial IP grants from rights holders (SYBO Games). They are indexed as <strong>UNVERIFIED metadata-only references</strong> and are strictly barred from automatic download or production assembly until manually cleared.
          </div>
        </div>
      )}

      {/* Category Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-zinc-800 pb-3">
        {CATEGORIES.map((cat) => {
          const isSelected = selectedCategory === cat.id;
          const count = cat.id === "all" ? sources.length : overview?.categories[cat.id]?.total || 0;
          return (
            <button
              key={cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                isSelected
                  ? "bg-cyan-600/20 border border-cyan-500/50 text-cyan-200"
                  : "border border-zinc-800/80 bg-zinc-900/40 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
              }`}
            >
              <span>{cat.icon}</span>
              <span>{cat.label}</span>
              <span className={`ml-1 rounded px-1.5 py-0.2 text-[10px] font-mono ${isSelected ? "bg-cyan-500/30 text-cyan-100" : "bg-zinc-800 text-zinc-500"}`}>
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Status & Search Filters */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-1 text-xs">
          <span className="text-zinc-500 text-[11px] mr-1">Status:</span>
          {["all", "AUTHORIZED", "UNVERIFIED", "cached", "UNAVAILABLE"].map((st) => (
            <button
              key={st}
              onClick={() => setSelectedStatus(st)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                selectedStatus === st
                  ? "bg-zinc-700 text-white"
                  : "text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200"
              }`}
            >
              {st === "all" ? "All" : st === "cached" ? "Cached Only" : st}
            </button>
          ))}
        </div>

        <div className="relative">
          <input
            type="text"
            placeholder="Search by title, creator, ID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full sm:w-64 rounded-lg border border-zinc-800 bg-zinc-900/80 px-3 py-1.5 text-xs text-white placeholder-zinc-500 focus:border-cyan-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Sources Table / Cards */}
      <div className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/40">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-zinc-800 bg-zinc-900/80 text-[11px] uppercase tracking-wider text-zinc-400">
              <tr>
                <th className="px-4 py-3">Source & Title</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Resolution</th>
                <th className="px-4 py-3">License & Rights</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {filteredSources.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-zinc-500">
                    No remote footage sources match the active filters.
                  </td>
                </tr>
              ) : (
                filteredSources.map((s) => {
                  const isAuth = s.source_status === "AUTHORIZED";
                  const isUnver = s.source_status === "UNVERIFIED";
                  const isUnavail = s.source_status === "UNAVAILABLE";
                  const isCached = s.download_status === "CACHED";
                  const isBusy = actionInProgress === s.source_id;

                  return (
                    <tr key={s.source_id} className="hover:bg-zinc-850/40 transition">
                      {/* Title & Creator */}
                      <td className="px-4 py-3">
                        <div className="flex items-start gap-3 max-w-sm">
                          <div className="h-12 w-9 flex-shrink-0 overflow-hidden rounded bg-zinc-800 border border-zinc-700/60">
                            <img
                              src={`https://img.youtube.com/vi/${s.video_id}/mqdefault.jpg`}
                              alt={s.video_title}
                              className="h-full w-full object-cover"
                              onError={(e) => {
                                (e.target as HTMLImageElement).style.display = "none";
                              }}
                            />
                          </div>
                          <div>
                            <p className="font-medium text-white line-clamp-1">{s.video_title}</p>
                            <p className="text-[11px] text-zinc-400 flex items-center gap-1.5 mt-0.5">
                              <span>{s.creator}</span>
                              <span className="text-zinc-600">•</span>
                              <a
                                href={s.original_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-cyan-400 hover:underline font-mono text-[10px]"
                              >
                                {s.video_id} ↗
                              </a>
                            </p>
                          </div>
                        </div>
                      </td>

                      {/* Category */}
                      <td className="px-4 py-3 font-mono text-zinc-300">
                        <span className="rounded bg-zinc-800/80 px-2 py-0.5 text-[11px]">
                          {s.category}
                        </span>
                      </td>

                      {/* Duration */}
                      <td className="px-4 py-3 font-mono text-zinc-300">
                        {Math.floor(s.duration / 60)}m {Math.floor(s.duration % 60)}s
                      </td>

                      {/* Resolution & Aspect */}
                      <td className="px-4 py-3 font-mono text-[11px] text-zinc-400">
                        <div>{s.resolution}</div>
                        <div className="text-[10px] text-zinc-500">{s.aspect_ratio}</div>
                      </td>

                      {/* License */}
                      <td className="px-4 py-3">
                        <div className="text-[11px] font-medium text-zinc-200">
                          {s.license_type}
                        </div>
                        <div className="text-[10px] text-zinc-400 mt-0.5">
                          {s.commercial_use ? (
                            <span className="text-emerald-400">Commercial OK</span>
                          ) : (
                            <span className="text-amber-400">Commercial Unverified</span>
                          )}
                        </div>
                      </td>

                      {/* Status */}
                      <td className="px-4 py-3">
                        <div className="flex flex-col gap-1 items-start">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                              isAuth
                                ? "bg-emerald-950 text-emerald-300 border border-emerald-800"
                                : isUnver
                                ? "bg-amber-950 text-amber-300 border border-amber-800"
                                : isUnavail
                                ? "bg-rose-950 text-rose-300 border border-rose-800"
                                : "bg-zinc-800 text-zinc-400"
                            }`}
                          >
                            {s.source_status}
                          </span>

                          {isCached && (
                            <span className="rounded bg-cyan-950 text-cyan-300 border border-cyan-800 px-1.5 py-0.2 text-[9px] font-mono">
                              CACHED ({Math.round((s.file_size_bytes || 0) / (1024 * 1024))}MB)
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Actions */}
                      <td className="px-4 py-3 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => setInspectSource(s)}
                            className="rounded border border-zinc-700 bg-zinc-800/80 px-2 py-1 text-[11px] text-zinc-300 hover:border-zinc-600 hover:text-white transition"
                          >
                            Inspect
                          </button>

                          {isAuth && !isCached && (
                            <button
                              onClick={() => handleTestDownload(s.source_id)}
                              disabled={isBusy}
                              className="rounded border border-cyan-800 bg-cyan-950/40 px-2 py-1 text-[11px] text-cyan-300 hover:bg-cyan-900/60 transition disabled:opacity-50"
                            >
                              {isBusy ? "Downloading..." : "Cache Test"}
                            </button>
                          )}

                          {isUnver && (
                            <button
                              onClick={() => handleAuthorize(s.source_id)}
                              disabled={isBusy}
                              className="rounded border border-emerald-800 bg-emerald-950/40 px-2 py-1 text-[11px] text-emerald-300 hover:bg-emerald-900/60 transition disabled:opacity-50"
                            >
                              Authorize
                            </button>
                          )}

                          <button
                            onClick={() => handleRemove(s.source_id)}
                            disabled={isBusy}
                            className="rounded border border-zinc-800 text-zinc-500 hover:border-rose-900 hover:text-rose-400 px-1.5 py-1 text-[11px] transition"
                            title="Remove reference from catalog"
                          >
                            ✕
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Source Inspection Modal */}
      {inspectSource && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="relative w-full max-w-2xl rounded-2xl border border-zinc-700 bg-zinc-900 p-6 shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between border-b border-zinc-800 pb-3">
              <div>
                <span className="text-[10px] font-mono uppercase tracking-wider text-cyan-400">
                  {inspectSource.category} • {inspectSource.source_id}
                </span>
                <h3 className="text-base font-bold text-white mt-0.5">{inspectSource.video_title}</h3>
              </div>
              <button
                onClick={() => setInspectSource(null)}
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white"
              >
                ✕
              </button>
            </div>

            {/* Quick Badges */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs font-mono">
              <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-2.5">
                <span className="text-zinc-500 text-[10px] block">STATUS</span>
                <span className="font-semibold text-emerald-300">{inspectSource.source_status}</span>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-2.5">
                <span className="text-zinc-500 text-[10px] block">DURATION</span>
                <span className="text-zinc-200">
                  {Math.floor(inspectSource.duration / 60)}m {Math.floor(inspectSource.duration % 60)}s
                </span>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-2.5">
                <span className="text-zinc-500 text-[10px] block">RESOLUTION</span>
                <span className="text-zinc-200">{inspectSource.resolution} (9:16)</span>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-2.5">
                <span className="text-zinc-500 text-[10px] block">DOWNLOAD CACHE</span>
                <span className={inspectSource.download_status === "CACHED" ? "text-cyan-300" : "text-zinc-400"}>
                  {inspectSource.download_status}
                </span>
              </div>
            </div>

            {/* Rights Evidence */}
            <div className="space-y-1.5">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Licensing & Verification Evidence
              </h4>
              <div className="rounded-lg border border-zinc-800 bg-zinc-950/70 p-3 text-xs text-zinc-300 leading-relaxed font-mono">
                {inspectSource.license_evidence}
              </div>
            </div>

            {/* Attribution Copy Block */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Required Creator Attribution
                </h4>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(inspectSource.attribution_text);
                    onShowToast("info", "Attribution Copied", "Credit snippet copied to clipboard.");
                  }}
                  className="text-xs text-cyan-400 hover:underline flex items-center gap-1"
                >
                  <CopyIcon className="h-3 w-3" /> Copy Credit
                </button>
              </div>
              <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-2.5 text-xs text-zinc-400 font-mono">
                {inspectSource.attribution_text}
              </div>
            </div>

            {/* Usage History */}
            {inspectSource.usage_history && inspectSource.usage_history.length > 0 && (
              <div className="space-y-1.5">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Recent Production Usage
                </h4>
                <div className="space-y-1">
                  {inspectSource.usage_history.slice(-3).map((u, i) => (
                    <div key={i} className="flex items-center justify-between rounded bg-zinc-950 px-2.5 py-1 text-[11px] text-zinc-400 font-mono">
                      <span>Job: {u.job_id}</span>
                      <span>Segment: {u.start}s – {u.end}s ({u.duration}s)</span>
                      <span>{new Date(u.timestamp).toLocaleDateString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Modal Actions */}
            <div className="flex items-center justify-between border-t border-zinc-800 pt-4">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleRecheck(inspectSource.source_id)}
                  disabled={actionInProgress === inspectSource.source_id}
                  className="rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-xs text-zinc-300 hover:text-white transition"
                >
                  Recheck Online
                </button>
                {inspectSource.source_status === "UNVERIFIED" && (
                  <button
                    onClick={() => handleAuthorize(inspectSource.source_id)}
                    disabled={actionInProgress === inspectSource.source_id}
                    className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 transition"
                  >
                    Authorize Rights
                  </button>
                )}
              </div>
              <button
                onClick={() => setInspectSource(null)}
                className="rounded-lg border border-zinc-700 bg-zinc-800 px-4 py-1.5 text-xs font-semibold text-zinc-200 hover:bg-zinc-700 transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
