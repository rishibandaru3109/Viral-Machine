"use client";

import React, { useState, useEffect, useMemo } from "react";
import { ExportedVideo } from "@/types/content";
import {
  FilmIcon,
  DownloadIcon,
  TrashIcon,
  PlayIcon,
  CloseIcon,
  RefreshIcon,
  SparklesIcon,
  SearchIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  ClockIcon,
  ShieldIcon,
  DatabaseIcon,
} from "./Icons";

type VideoGalleryProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onNavigateToStudio: () => void;
};

export function VideoGallery({ onShowToast, onNavigateToStudio }: VideoGalleryProps) {
  const [videos, setVideos] = useState<ExportedVideo[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [categoryCounts, setCategoryCounts] = useState<Record<string, number>>({});
  const [statusCounts, setStatusCounts] = useState<Record<string, number>>({});
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [activePlaybackVideo, setActivePlaybackVideo] = useState<ExportedVideo | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Filters & Search & Pagination
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [selectedStatus, setSelectedStatus] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [includeFootage, setIncludeFootage] = useState<boolean>(false);
  const itemsPerPage = 12;

  const fetchVideos = () => {
    setIsLoading(true);
    const params = new URLSearchParams();
    if (selectedCategory !== "all") params.append("category", selectedCategory);
    if (selectedStatus !== "all") params.append("status", selectedStatus);
    if (searchQuery.trim()) params.append("search", searchQuery.trim());
    if (includeFootage) params.append("include_footage", "true");

    fetch(`http://127.0.0.1:8000/api/video/gallery?${params.toString()}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && Array.isArray(data.videos)) {
          setVideos(data.videos);
          setTotalCount(data.total || data.videos.length);
          if (data.counts_by_category) setCategoryCounts(data.counts_by_category);
          if (data.counts_by_status) setStatusCounts(data.counts_by_status);
        }
        setIsLoading(false);
      })
      .catch(() => setIsLoading(false));
  };

  useEffect(() => {
    fetchVideos();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCategory, selectedStatus, searchQuery, includeFootage]);

  const handleDelete = async (videoId: string) => {
    setDeletingId(videoId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/video/${videoId}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Failed to delete video");
      setVideos((prev) => prev.filter((v) => v.id !== videoId && v.video_id !== videoId));
      onShowToast("success", "Video Removed", "Video removed from vault registry.");
      if (activePlaybackVideo?.id === videoId || activePlaybackVideo?.video_id === videoId) {
        setActivePlaybackVideo(null);
      }
    } catch {
      onShowToast("error", "Delete Failed", "Unable to remove video file.");
    } finally {
      setDeletingId(null);
    }
  };

  // Pagination calculation
  const totalPages = Math.max(1, Math.ceil(videos.length / itemsPerPage));
  const displayedVideos = useMemo(() => {
    const start = (currentPage - 1) * itemsPerPage;
    return videos.slice(start, start + itemsPerPage);
  }, [videos, currentPage, itemsPerPage]);

  const categoryPills = [
    { id: "all", label: "All Videos", count: totalCount },
    { id: "serialized_episode", label: "Serialized Shorts", count: categoryCounts["serialized_episode"] || 0 },
    { id: "explainer", label: "Explainers", count: categoryCounts["explainer"] || 0 },
    { id: "animation_preview", label: "Previews & Demos", count: categoryCounts["animation_preview"] || 0 },
    { id: "source_footage", label: "Footage Library", count: categoryCounts["source_footage"] || 0 },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
              <FilmIcon className="w-5 h-5 text-violet-400" /> Unified Video Vault
            </h2>
            <span className="inline-flex items-center gap-1 rounded-full bg-violet-500/15 border border-violet-500/30 px-2.5 py-0.5 text-xs font-semibold text-violet-300">
              <DatabaseIcon className="w-3 h-3" /> {totalCount} Assets Indexed
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[11px] font-medium text-emerald-400">
              <ShieldIcon className="w-3 h-3" /> Safe Storage
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-400">
            Complete inventory of rendered 1080×1920 60FPS vertical shorts, staged drafts, published uploads, and source footage.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={fetchVideos}
            disabled={isLoading}
            className="flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
          >
            <RefreshIcon className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
            <span>Refresh Vault</span>
          </button>

          <button
            type="button"
            onClick={onNavigateToStudio}
            className="flex items-center gap-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 px-3.5 py-2 text-xs font-semibold text-white shadow-md transition"
          >
            <SparklesIcon className="w-3.5 h-3.5" />
            <span>Launch Factory</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between bg-[#0e0f17] p-3 rounded-2xl border border-white/[0.06]">
        {/* Category Tabs */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0 scrollbar-none">
          {categoryPills.map((pill) => (
            <button
              key={pill.id}
              onClick={() => {
                setSelectedCategory(pill.id);
                setCurrentPage(1);
                if (pill.id === "source_footage") setIncludeFootage(true);
              }}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium whitespace-nowrap transition ${
                selectedCategory === pill.id
                  ? "bg-violet-600 text-white shadow"
                  : "bg-white/[0.04] text-zinc-400 hover:bg-white/[0.08] hover:text-white"
              }`}
            >
              <span>{pill.label}</span>
              {pill.count > 0 && (
                <span
                  className={`px-1.5 py-0.2 rounded-full text-[10px] font-mono ${
                    selectedCategory === pill.id ? "bg-white/20 text-white" : "bg-white/10 text-zinc-400"
                  }`}
                >
                  {pill.count}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Search & Status Filter */}
        <div className="flex items-center gap-2">
          {/* Status Dropdown */}
          <select
            value={selectedStatus}
            onChange={(e) => {
              setSelectedStatus(e.target.value);
              setCurrentPage(1);
            }}
            className="rounded-xl border border-white/[0.08] bg-[#141522] px-3 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-violet-500"
          >
            <option value="all">All Statuses ({totalCount})</option>
            <option value="ready">Ready ({statusCounts["ready"] || 0})</option>
            <option value="staged">Staged ({statusCounts["staged"] || 0})</option>
            <option value="published">Published ({statusCounts["published"] || 0})</option>
            <option value="unverified">Unverified ({statusCounts["unverified"] || 0})</option>
            <option value="dry_run_completed">Simulated ({statusCounts["dry_run_completed"] || 0})</option>
            <option value="missing_file">Missing Files ({statusCounts["missing_file"] || 0})</option>
          </select>

          {/* Search Input */}
          <div className="relative min-w-[200px]">
            <SearchIcon className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="Search by title or file..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full rounded-xl border border-white/[0.08] bg-[#141522] pl-8 pr-3 py-1.5 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-violet-500"
            />
          </div>
        </div>
      </div>

      {/* Video Modal Player */}
      {activePlaybackVideo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-in fade-in">
          <div className="relative w-full max-w-sm rounded-3xl border border-white/[0.1] bg-[#0c0d12] p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-white/[0.06] pb-3">
              <div className="pr-2 truncate">
                <h4 className="text-xs font-bold text-white truncate">
                  {activePlaybackVideo.title}
                </h4>
                <p className="text-[10px] font-mono text-zinc-500 truncate">
                  {activePlaybackVideo.filename}
                </p>
              </div>
              <button
                onClick={() => setActivePlaybackVideo(null)}
                className="text-zinc-400 hover:text-white p-1 rounded-lg hover:bg-white/[0.08]"
              >
                <CloseIcon className="w-4 h-4" />
              </button>
            </div>

            <div className="overflow-hidden rounded-2xl bg-black aspect-[9/16] relative border border-white/[0.08]">
              {activePlaybackVideo.missing_file ? (
                <div className="w-full h-full flex flex-col items-center justify-center p-6 text-center text-zinc-400">
                  <AlertCircleIcon className="w-10 h-10 text-amber-400 mb-2" />
                  <p className="text-xs font-semibold text-white">Physical File Missing</p>
                  <p className="text-[11px] mt-1 text-zinc-500">Record exists in registry, but video file was moved or archived.</p>
                </div>
              ) : (
                <video
                  src={`http://127.0.0.1:8000${activePlaybackVideo.url}`}
                  controls
                  autoPlay
                  className="w-full h-full object-cover"
                />
              )}
            </div>

            <div className="flex items-center justify-between text-xs pt-1">
              {!activePlaybackVideo.missing_file && (
                <a
                  href={`http://127.0.0.1:8000${activePlaybackVideo.url}`}
                  download={activePlaybackVideo.filename}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white px-4 py-2 font-semibold transition"
                >
                  <DownloadIcon className="w-3.5 h-3.5" />
                  <span>Download MP4</span>
                </a>
              )}

              <span className="text-[11px] font-mono text-zinc-400">
                ⏱ {activePlaybackVideo.duration ? `${activePlaybackVideo.duration.toFixed(1)}s` : "N/A"} • {(activePlaybackVideo.file_size / 1024 / 1024).toFixed(2)} MB
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && videos.length === 0 && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-12 text-center flex flex-col items-center justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-violet-500/10 border border-violet-500/20 text-3xl text-violet-400 mb-4">
            🎬
          </div>
          <h3 className="text-base font-bold text-white">No Videos Found</h3>
          <p className="mt-2 max-w-sm text-xs text-zinc-400 leading-relaxed">
            No media matching category &quot;{selectedCategory}&quot; and status &quot;{selectedStatus}&quot;. Try adjusting your search or filters.
          </p>
          <button
            type="button"
            onClick={() => {
              setSelectedCategory("all");
              setSelectedStatus("all");
              setSearchQuery("");
            }}
            className="mt-6 rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-semibold text-white shadow-lg transition"
          >
            Clear All Filters
          </button>
        </div>
      )}

      {/* Videos Grid */}
      <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4">
        {displayedVideos.map((vid) => {
          const isCompliant = vid.duration_compliant;
          const isStaged = vid.status === "staged";
          const isPublished = vid.status === "published";
          const isMissing = vid.missing_file || vid.status === "missing_file";

          return (
            <div
              key={vid.id || vid.video_id || vid.filename}
              className={`group rounded-2xl border bg-[#0f1016] p-4 flex flex-col justify-between transition shadow-lg ${
                isMissing
                  ? "border-red-500/30 hover:border-red-500/50 bg-red-950/10"
                  : isPublished
                  ? "border-emerald-500/20 hover:border-emerald-500/40"
                  : isStaged
                  ? "border-violet-500/30 hover:border-violet-500/50"
                  : "border-white/[0.07] hover:border-violet-500/30 hover:bg-[#12131b]"
              }`}
            >
              <div>
                {/* Thumbnail / Video Preview Placeholder */}
                <div
                  onClick={() => setActivePlaybackVideo(vid)}
                  className="relative aspect-[9/16] max-h-72 w-full overflow-hidden rounded-xl bg-gradient-to-br from-[#18112c] to-[#0c0d12] flex items-center justify-center cursor-pointer border border-white/[0.06] group-hover:border-violet-500/40 transition"
                >
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-violet-600/80 text-white shadow-xl group-hover:scale-110 transition">
                    <PlayIcon className="w-5 h-5 ml-0.5" />
                  </div>

                  {/* Top-left: Duration Badge */}
                  <div
                    className={`absolute top-2.5 left-2.5 rounded-md px-2 py-0.5 text-[10px] font-mono font-medium backdrop-blur-md ${
                      isCompliant === true
                        ? "bg-emerald-950/80 text-emerald-300 border border-emerald-500/40"
                        : isCompliant === false
                        ? "bg-amber-950/80 text-amber-300 border border-amber-500/40"
                        : "bg-black/60 text-zinc-300"
                    }`}
                  >
                    ⏱ {vid.duration ? `${vid.duration.toFixed(1)}s` : vid.duration_formatted || "N/A"}
                  </div>

                  {/* Top-right: Status Badge */}
                  <div className="absolute top-2.5 right-2.5">
                    {isPublished ? (
                      <span className="flex items-center gap-1 rounded-md bg-emerald-600/90 text-white px-2 py-0.5 text-[10px] font-bold shadow">
                        <CheckCircleIcon className="w-3 h-3" /> Published
                      </span>
                    ) : isStaged ? (
                      <span className="flex items-center gap-1 rounded-md bg-indigo-600/90 text-white px-2 py-0.5 text-[10px] font-bold shadow">
                        <ClockIcon className="w-3 h-3" /> Staged
                      </span>
                    ) : vid.status === "unverified" ? (
                      <span className="flex items-center gap-1 rounded-md bg-amber-600/90 text-white px-2 py-0.5 text-[10px] font-bold shadow" title="Contradictory state: no verified YouTube Video ID">
                        <AlertCircleIcon className="w-3 h-3" /> Unverified
                      </span>
                    ) : vid.status === "dry_run_completed" ? (
                      <span className="flex items-center gap-1 rounded-md bg-sky-600/90 text-white px-2 py-0.5 text-[10px] font-bold shadow">
                        <ClockIcon className="w-3 h-3" /> Simulated
                      </span>
                    ) : isMissing ? (
                      <span className="flex items-center gap-1 rounded-md bg-red-600/90 text-white px-2 py-0.5 text-[10px] font-bold shadow">
                        <AlertCircleIcon className="w-3 h-3" /> Missing
                      </span>
                    ) : (
                      <span className="rounded-md bg-zinc-800/80 text-zinc-300 px-2 py-0.5 text-[10px] font-medium backdrop-blur-md">
                        Ready
                      </span>
                    )}
                  </div>

                  {/* Bottom: Title Bar */}
                  <div className="absolute bottom-2.5 left-2.5 right-2.5 truncate rounded-md bg-black/75 backdrop-blur-md px-2.5 py-1 text-[10px] font-semibold text-white">
                    {vid.title}
                  </div>
                </div>

                {/* Title & Category */}
                <div className="mt-3">
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded-md bg-white/[0.05] text-violet-300">
                      {vid.category?.replace("_", " ").toUpperCase() || "SHORT"}
                    </span>
                    {isCompliant === true && (
                      <span className="text-[9px] font-semibold text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20">
                        ✓ 50s Target
                      </span>
                    )}
                  </div>

                  <h4 className="mt-1.5 text-xs font-bold text-white tracking-tight line-clamp-1" title={vid.title}>
                    {vid.title}
                  </h4>
                  <p className="mt-0.5 text-[10px] text-zinc-500 font-mono truncate" title={vid.filename}>
                    {vid.filename}
                  </p>
                  <p className="mt-1 text-[10px] text-zinc-400 font-mono">
                    {vid.resolution || "1080x1920"} • {vid.fps || 60}FPS • {(vid.file_size / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>
              </div>

              {/* Footer Actions */}
              <div className="mt-4 pt-3 border-t border-white/[0.05] flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setActivePlaybackVideo(vid)}
                  className="flex-1 rounded-xl bg-violet-600/20 hover:bg-violet-600/30 text-violet-300 border border-violet-500/30 py-1.5 text-xs font-semibold transition text-center"
                >
                  Play ▶
                </button>

                {!isMissing && (
                  <a
                    href={`http://127.0.0.1:8000${vid.url}`}
                    download={vid.filename}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-2 text-zinc-400 hover:text-white hover:bg-white/[0.08] transition"
                    title="Download MP4"
                  >
                    <DownloadIcon className="w-3.5 h-3.5" />
                  </a>
                )}

                <button
                  type="button"
                  disabled={deletingId === vid.id}
                  onClick={() => handleDelete(vid.id || vid.video_id || vid.filename || "")}
                  className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-2 text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition"
                  title="Remove from vault registry"
                >
                  <TrashIcon className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-white/[0.07] pt-4 text-xs text-zinc-400">
          <div>
            Showing {(currentPage - 1) * itemsPerPage + 1} to{" "}
            {Math.min(currentPage * itemsPerPage, videos.length)} of {videos.length} videos
          </div>

          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="px-3 py-1.5 rounded-xl border border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:bg-white/[0.08] disabled:opacity-40 transition"
            >
              Previous
            </button>

            <div className="flex items-center gap-1 font-mono text-[11px]">
              {Array.from({ length: totalPages }, (_, i) => i + 1).map((pg) => (
                <button
                  key={pg}
                  onClick={() => setCurrentPage(pg)}
                  className={`w-7 h-7 rounded-lg flex items-center justify-center font-bold transition ${
                    currentPage === pg ? "bg-violet-600 text-white" : "hover:bg-white/[0.08] text-zinc-400"
                  }`}
                >
                  {pg}
                </button>
              ))}
            </div>

            <button
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="px-3 py-1.5 rounded-xl border border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:bg-white/[0.08] disabled:opacity-40 transition"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
