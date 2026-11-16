"use client";

import React, { useState, useEffect } from "react";
import { ContentDraft } from "@/types/content";
import {
  FilmIcon,
  TrashIcon,
  CopyIcon,
  CheckIcon,
  SearchIcon,
  RefreshIcon,
  SparklesIcon,
  AlertCircleIcon,
} from "./Icons";

type VideoLibraryProps = {
  onLoadDraft: (draft: ContentDraft) => void;
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onOpenContentFactory: () => void;
  onLibraryCountChange?: (count: number) => void;
  onProduceVideo?: (draft: ContentDraft) => void;
};

export function VideoLibrary({
  onLoadDraft,
  onShowToast,
  onOpenContentFactory,
  onLibraryCountChange,
  onProduceVideo,
}: VideoLibraryProps) {
  const [drafts, setDrafts] = useState<ContentDraft[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedNicheFilter, setSelectedNicheFilter] = useState<string>("all");

  // Deletion state
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  // Copy feedback state
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const fetchLibrary = () => {
    setIsLoading(true);
    fetch("http://127.0.0.1:8000/api/content/library")
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Failed to load library (Status ${response.status})`);
        }
        return response.json();
      })
      .then((data) => {
        const items: ContentDraft[] = Array.isArray(data.items) ? data.items : [];
        setDrafts(items);
        setError(null);
        setIsLoading(false);
        if (onLibraryCountChange) {
          onLibraryCountChange(items.length);
        }
      })
      .catch((err: unknown) => {
        const msg = err instanceof Error ? err.message : "Backend unavailable at http://127.0.0.1:8000";
        setError(msg);
        setIsLoading(false);
      });
  };

  useEffect(() => {
    let ignore = false;

    fetch("http://127.0.0.1:8000/api/content/library")
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Failed to load library (Status ${response.status})`);
        }
        return response.json();
      })
      .then((data) => {
        if (!ignore) {
          const items: ContentDraft[] = Array.isArray(data.items) ? data.items : [];
          setDrafts(items);
          setError(null);
          setIsLoading(false);
          if (onLibraryCountChange) {
            onLibraryCountChange(items.length);
          }
        }
      })
      .catch((err: unknown) => {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Backend unavailable at http://127.0.0.1:8000";
          setError(msg);
          setIsLoading(false);
        }
      });

    return () => {
      ignore = true;
    };
  }, [onLibraryCountChange]);

  const handleDelete = async (contentId: string) => {
    setDeletingId(contentId);

    try {
      const response = await fetch(`http://127.0.0.1:8000/api/content/${contentId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Failed to delete (Status ${response.status})`);
      }

      const updated = drafts.filter((d) => d.id !== contentId);
      setDrafts(updated);
      setConfirmDeleteId(null);
      if (onLibraryCountChange) {
        onLibraryCountChange(updated.length);
      }
      onShowToast("success", "Draft Deleted", "Script draft has been removed from your library.");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to delete draft";
      onShowToast("error", "Deletion Failed", msg);
    } finally {
      setDeletingId(null);
    }
  };

  const handleCopyScript = (draft: ContentDraft) => {
    let text = `TITLE: ${draft.title}\n\n`;
    text += `HOOK: ${draft.hook}\n\n`;
    text += `SCENES:\n`;
    draft.scenes.forEach((s) => {
      text += `Scene ${s.scene}: ${s.narration}\n`;
    });
    text += `\nCTA: ${draft.cta}\n\n`;
    text += `CAPTION: ${draft.caption}\n\n`;
    text += `TAGS: ${draft.hashtags.join(" ")}`;

    navigator.clipboard.writeText(text).then(() => {
      setCopiedId(draft.id);
      onShowToast("info", "Script Copied", `"${draft.title}" copied to clipboard.`);
      setTimeout(() => setCopiedId(null), 2000);
    });
  };

  // Filter drafts
  const filteredDrafts = drafts.filter((draft) => {
    const matchesNiche =
      selectedNicheFilter === "all" ||
      draft.niche?.toLowerCase() === selectedNicheFilter.toLowerCase();

    const matchesQuery =
      searchQuery.trim() === "" ||
      draft.title?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      draft.hook?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      draft.caption?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      draft.idea?.toLowerCase().includes(searchQuery.toLowerCase());

    return matchesNiche && matchesQuery;
  });

  const getNicheBadge = (niche: string) => {
    switch (niche?.toLowerCase()) {
      case "horror":
        return { label: "Horror", icon: "💀", color: "text-purple-300 border-purple-500/30 bg-purple-500/10" };
      case "drama":
        return { label: "Drama", icon: "🎭", color: "text-amber-300 border-amber-500/30 bg-amber-500/10" };
      case "brainrot":
        return { label: "Brainrot", icon: "⚡", color: "text-rose-300 border-rose-500/30 bg-rose-500/10" };
      case "facts":
        return { label: "Facts", icon: "🔍", color: "text-cyan-300 border-cyan-500/30 bg-cyan-500/10" };
      default:
        return { label: niche || "General", icon: "✳", color: "text-violet-300 border-violet-500/30 bg-violet-500/10" };
    }
  };

  const formatDate = (isoString?: string) => {
    if (!isoString) return "Recent";
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "Recent";
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <FilmIcon className="w-5 h-5 text-violet-400" /> Video Library
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Browse, manage, copy, or reopen saved viral scripts ({drafts.length} total saved).
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={fetchLibrary}
            disabled={isLoading}
            className="flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
            title="Refresh library"
          >
            <RefreshIcon className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>

          <button
            type="button"
            onClick={onOpenContentFactory}
            className="flex items-center gap-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 px-3.5 py-2 text-xs font-semibold text-white shadow-md shadow-violet-950/40 transition"
          >
            <SparklesIcon className="w-3.5 h-3.5" />
            <span>New Script</span>
          </button>
        </div>
      </div>

      {/* Filter Toolbar: Search Bar + Niche Filter Pills */}
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        {/* Search */}
        <div className="relative flex-1 max-w-md">
          <SearchIcon className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by title, hook, or premise..."
            className="w-full rounded-xl border border-white/[0.08] bg-[#0c0d12] pl-10 pr-4 py-2.5 text-xs text-white placeholder-zinc-500 focus:border-violet-500 focus:outline-none transition"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-zinc-500 hover:text-zinc-200"
            >
              Clear
            </button>
          )}
        </div>

        {/* Niche Filter Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: "all", label: "All Niches" },
            { id: "horror", label: "Horror" },
            { id: "drama", label: "Drama" },
            { id: "brainrot", label: "Brainrot" },
            { id: "facts", label: "Facts" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setSelectedNicheFilter(tab.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                selectedNicheFilter === tab.id
                  ? "bg-violet-500/20 text-violet-300 ring-1 ring-violet-500/30"
                  : "bg-white/[0.02] text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="rounded-2xl border border-red-500/30 bg-[#1c0d0f] p-4 text-xs text-red-200 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <AlertCircleIcon className="w-4 h-4 text-red-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={fetchLibrary}
            className="rounded-lg bg-red-500/20 hover:bg-red-500/30 px-3 py-1 text-[11px] font-semibold text-red-100 transition"
          >
            Retry
          </button>
        </div>
      )}

      {/* Loading Skeleton */}
      {isLoading && drafts.length === 0 && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="rounded-2xl border border-white/[0.06] bg-[#0f1016] p-5 space-y-4 animate-pulse"
            >
              <div className="flex justify-between items-center">
                <div className="h-4 w-20 rounded bg-zinc-800" />
                <div className="h-4 w-12 rounded bg-zinc-800" />
              </div>
              <div className="h-6 w-3/4 rounded bg-zinc-800" />
              <div className="h-12 w-full rounded bg-zinc-800" />
              <div className="h-4 w-1/2 rounded bg-zinc-800" />
            </div>
          ))}
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !error && filteredDrafts.length === 0 && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-12 text-center flex flex-col items-center justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-violet-500/10 border border-violet-500/20 text-3xl text-violet-400 mb-4">
            ▤
          </div>

          <h3 className="text-base font-bold text-white">
            {searchQuery || selectedNicheFilter !== "all"
              ? "No matching drafts found"
              : "No Saved Video Scripts Yet"}
          </h3>

          <p className="mt-2 max-w-sm text-xs text-zinc-400 leading-relaxed">
            {searchQuery || selectedNicheFilter !== "all"
              ? "Try adjusting your search terms or niche filters."
              : "Generate an algorithmic video script in Content Factory and save it here for production."}
          </p>

          <button
            type="button"
            onClick={
              searchQuery || selectedNicheFilter !== "all"
                ? () => {
                    setSearchQuery("");
                    setSelectedNicheFilter("all");
                  }
                : onOpenContentFactory
            }
            className="mt-6 rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-semibold text-white shadow-lg shadow-violet-950/40 transition"
          >
            {searchQuery || selectedNicheFilter !== "all"
              ? "Reset Filters"
              : "Launch Content Factory →"}
          </button>
        </div>
      )}

      {/* Drafts Grid */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {filteredDrafts.map((draft) => {
          const badge = getNicheBadge(draft.niche);
          const isDeleting = deletingId === draft.id;
          const isConfirming = confirmDeleteId === draft.id;

          return (
            <div
              key={draft.id}
              className="rounded-2xl border border-white/[0.07] bg-[#0f1016] p-5 flex flex-col justify-between transition-all duration-200 hover:border-violet-500/30 hover:bg-[#12131b] shadow-lg"
            >
              <div>
                {/* Card Header: Niche & Duration & Date */}
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span
                      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${badge.color}`}
                    >
                      <span>{badge.icon}</span>
                      <span>{badge.label}</span>
                    </span>
                    <span className="rounded-md border border-white/[0.06] bg-white/[0.02] px-2 py-0.5 text-[10px] font-mono text-zinc-400">
                      {draft.duration}s
                    </span>
                    <span className="rounded-md border border-white/[0.06] bg-white/[0.02] px-2 py-0.5 text-[10px] text-zinc-500">
                      {draft.scenes?.length || 0} scenes
                    </span>
                  </div>

                  <span className="text-[10px] text-zinc-500 font-mono">
                    {formatDate(draft.created_at)}
                  </span>
                </div>

                {/* Title */}
                <h3 className="text-sm font-bold text-white tracking-tight leading-snug line-clamp-2">
                  {draft.title}
                </h3>

                {/* Hook Quote */}
                <div className="mt-3 rounded-xl border border-amber-500/20 bg-amber-500/[0.04] p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-amber-300 mb-1">
                    ⚡ Hook
                  </p>
                  <p className="text-xs text-amber-100/90 italic leading-relaxed line-clamp-2">
                    &ldquo;{draft.hook}&rdquo;
                  </p>
                </div>

                {/* Hashtags Preview */}
                {draft.hashtags && draft.hashtags.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1">
                    {draft.hashtags.slice(0, 4).map((tag, idx) => (
                      <span
                        key={idx}
                        className="text-[10px] font-medium text-violet-300/80 bg-violet-500/10 px-2 py-0.5 rounded"
                      >
                        {tag}
                      </span>
                    ))}
                    {draft.hashtags.length > 4 && (
                      <span className="text-[10px] text-zinc-500 self-center">
                        +{draft.hashtags.length - 4}
                      </span>
                    )}
                  </div>
                )}
              </div>

              {/* Card Footer Actions */}
              <div className="mt-5 pt-3 border-t border-white/[0.06] flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onLoadDraft(draft)}
                  className="flex-1 rounded-xl bg-violet-600/20 hover:bg-violet-600/30 text-violet-300 border border-violet-500/30 px-2.5 py-1.5 text-xs font-semibold transition text-center"
                >
                  Edit →
                </button>

                {onProduceVideo && (
                  <button
                    type="button"
                    onClick={() => onProduceVideo(draft)}
                    className="rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white px-2.5 py-1.5 text-xs font-semibold shadow-md transition"
                    title="Produce 1080x1920 MP4 Video"
                  >
                    Produce 🎬
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => handleCopyScript(draft)}
                  className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-2 text-zinc-400 hover:text-white hover:bg-white/[0.08] transition"
                  title="Copy full script"
                >
                  {copiedId === draft.id ? (
                    <CheckIcon className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <CopyIcon className="w-3.5 h-3.5" />
                  )}
                </button>

                {/* Delete / Confirm Delete Action */}
                {isConfirming ? (
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={isDeleting}
                      onClick={() => handleDelete(draft.id)}
                      className="rounded-xl bg-red-600 hover:bg-red-500 text-white px-2.5 py-1.5 text-[11px] font-bold transition disabled:opacity-50"
                    >
                      {isDeleting ? "..." : "Delete"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(null)}
                      className="rounded-xl border border-white/[0.08] bg-white/[0.03] px-2 py-1.5 text-[11px] text-zinc-400 hover:text-white transition"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDeleteId(draft.id)}
                    className="rounded-xl border border-white/[0.08] bg-white/[0.03] p-2 text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition"
                    title="Delete draft"
                  >
                    <TrashIcon className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
