"use client";

import React, { useState, useEffect } from "react";
import { FootageCategoryInfo, FootageStatusResponse } from "@/types/content";
import { SpinnerIcon, CheckIcon, CopyIcon } from "./Icons";

type BackgroundFootageViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onNavigateToStudio?: () => void;
};

export function BackgroundFootageView({
  onShowToast,
  onNavigateToStudio,
}: BackgroundFootageViewProps) {
  const [loading, setLoading] = useState<boolean>(true);
  const [rescanning, setRescanning] = useState<boolean>(false);
  const [data, setData] = useState<FootageStatusResponse | null>(null);
  const [copiedFolder, setCopiedFolder] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    fetch("http://127.0.0.1:8000/api/footage/categories")
      .then((res) => (res.ok ? res.json() : null))
      .then((json: FootageStatusResponse | null) => {
        if (!ignore && json) {
          setData(json);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!ignore) {
          setLoading(false);
        }
      });

    return () => {
      ignore = true;
    };
  }, []);

  const handleRescan = async () => {
    setRescanning(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/footage/rescan", { method: "POST" });
      if (!res.ok) throw new Error("Rescan failed");
      const refreshedRes = await fetch("http://127.0.0.1:8000/api/footage/categories");
      if (refreshedRes.ok) {
        const json = await refreshedRes.json();
        setData(json);
      }
      onShowToast("success", "Library Rescanned", "Footage folders successfully refreshed.");
    } catch {
      onShowToast("error", "Rescan Failed", "Could not rescan footage folders.");
    } finally {
      setRescanning(false);
    }
  };

  const handleCopyPath = (pathText: string) => {
    navigator.clipboard.writeText(pathText);
    setCopiedFolder(pathText);
    onShowToast("info", "Path Copied", `Copied "${pathText}" to clipboard.`);
    setTimeout(() => setCopiedFolder(null), 2500);
  };

  if (loading) {
    return (
      <div className="flex h-96 flex-col items-center justify-center gap-3">
        <SpinnerIcon className="h-8 w-8 text-violet-400 animate-spin" />
        <p className="text-xs text-zinc-400">Scanning local background footage repository...</p>
      </div>
    );
  }

  const categories = data?.categories || [];
  const totalClips = data?.total_clips || 0;
  const totalDuration = data?.total_duration || 0;
  const readyCategoriesCount = categories.filter((c) => c.clip_count > 0).length;

  return (
    <div className="space-y-8">
      {/* Top Banner */}
      <div className="relative overflow-hidden rounded-3xl border border-violet-500/20 bg-gradient-to-br from-[#121320] via-[#0b0c14] to-[#08090d] p-8 md:p-10">
        <div className="absolute right-0 top-0 h-80 w-80 rounded-full bg-violet-600/10 blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="mb-2 flex items-center gap-2">
              <span className="rounded-full bg-violet-500/20 px-2.5 py-0.5 text-[10px] font-mono font-bold tracking-wider text-violet-300 border border-violet-500/30 uppercase">
                REUSABLE B-ROLL ENGINE
              </span>
              <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[10px] font-mono text-emerald-400 border border-emerald-500/20">
                100% LOCAL & SAFE
              </span>
            </div>
            <h2 className="text-2xl font-bold tracking-tight text-white md:text-3xl">
              Background Footage Library
            </h2>
            <p className="mt-2 max-w-xl text-xs leading-5 text-zinc-400">
              Produce viral short-form videos using reusable gameplay, satisfying loops, and
              atmospheric footage. Horizontal clips are smart-cropped to vertical 9:16, audio is
              automatically muted, and subtitle retention cards are burned in the foreground.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={handleRescan}
              disabled={rescanning}
              className="flex items-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-2.5 text-xs font-semibold text-zinc-200 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50 cursor-pointer"
            >
              {rescanning ? (
                <>
                  <SpinnerIcon className="h-4 w-4 animate-spin text-violet-400" />
                  <span>Scanning Folders...</span>
                </>
              ) : (
                <>
                  <span>↻</span>
                  <span>Rescan Library</span>
                </>
              )}
            </button>

            {onNavigateToStudio && (
              <button
                onClick={onNavigateToStudio}
                className="flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-violet-900/40 hover:bg-violet-500 transition cursor-pointer"
              >
                <span>Create Video with Footage</span>
                <span>→</span>
              </button>
            )}
          </div>
        </div>

        {/* Local Directory Helper */}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.08] bg-black/40 px-4 py-3 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-zinc-500 font-mono">Storage folder:</span>
            <code className="rounded bg-white/[0.05] px-2 py-1 font-mono text-violet-300">
              backend/storage/footage/
            </code>
          </div>
          <button
            onClick={() => handleCopyPath("backend/storage/footage/")}
            className="flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1 text-[11px] text-zinc-400 hover:bg-white/[0.08] hover:text-zinc-200 transition cursor-pointer"
          >
            {copiedFolder === "backend/storage/footage/" ? (
              <>
                <CheckIcon className="h-3 w-3 text-emerald-400" />
                <span className="text-emerald-400">Copied</span>
              </>
            ) : (
              <>
                <CopyIcon className="h-3 w-3" />
                <span>Copy Path</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Operational Metrics Bar */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5">
          <p className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
            TOTAL CLIPS FOUND
          </p>
          <p className="mt-2 text-2xl font-bold font-mono text-white">{totalClips}</p>
          <p className="mt-1 text-[11px] text-zinc-400">Across 7 category repositories</p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5">
          <p className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
            TOTAL RUNTIME
          </p>
          <p className="mt-2 text-2xl font-bold font-mono text-violet-300">
            {totalDuration.toFixed(1)}s
          </p>
          <p className="mt-1 text-[11px] text-zinc-400">Available background media</p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5">
          <p className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
            CATEGORIES READY
          </p>
          <p className="mt-2 text-2xl font-bold font-mono text-emerald-400">
            {readyCategoriesCount} / {categories.length}
          </p>
          <p className="mt-1 text-[11px] text-zinc-400">Active for automatic matching</p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.025] p-5">
          <p className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
            FALLBACK POLICY
          </p>
          <p className="mt-2 text-base font-semibold text-zinc-200">AI / Procedural</p>
          <p className="mt-1 text-[11px] text-zinc-400">Zero broken jobs if folder empty</p>
        </div>
      </div>

      {/* Categories Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-white">Footage Categories</h3>
            <p className="text-xs text-zinc-500">
              Drop `.mp4`, `.mov`, or `.webm` files into the respective subfolder below.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {categories.map((cat: FootageCategoryInfo) => {
            const hasClips = cat.clip_count > 0;
            const isSufficient = cat.has_sufficient_footage;

            return (
              <div
                key={cat.id}
                className={`relative flex flex-col justify-between rounded-2xl border p-5 transition ${
                  hasClips
                    ? "border-violet-500/30 bg-violet-950/[0.08]"
                    : "border-white/[0.07] bg-white/[0.02]"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/[0.05] text-xl">
                        {cat.icon}
                      </span>
                      <div>
                        <h4 className="font-semibold text-sm text-white">{cat.label}</h4>
                        <span className="text-[10px] font-mono text-zinc-500">{cat.id}/</span>
                      </div>
                    </div>

                    {/* Status Badge */}
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-mono font-semibold border ${
                        isSufficient
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                          : hasClips
                          ? "bg-amber-500/10 text-amber-400 border-amber-500/30"
                          : "bg-white/[0.05] text-zinc-400 border-white/[0.08]"
                      }`}
                    >
                      {isSufficient
                        ? "Ready (≥15s)"
                        : hasClips
                        ? "Low (<15s)"
                        : "Empty (0 clips)"}
                    </span>
                  </div>

                  <p className="mt-3 text-xs leading-5 text-zinc-400">{cat.description}</p>

                  {/* Recommended Niches */}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {cat.recommended_niches.map((niche) => (
                      <span
                        key={niche}
                        className="rounded-md bg-white/[0.04] px-2 py-0.5 text-[10px] font-mono text-zinc-300 border border-white/[0.05]"
                      >
                        #{niche}
                      </span>
                    ))}
                  </div>

                  {/* Clips list if clips exist */}
                  {hasClips && (
                    <div className="mt-4 rounded-xl border border-white/[0.06] bg-black/30 p-3 space-y-1.5">
                      <p className="text-[10px] font-semibold text-zinc-400 uppercase tracking-wider">
                        Available Clips:
                      </p>
                      {cat.clips.map((clip, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between text-[11px] text-zinc-300"
                        >
                          <span className="truncate max-w-[180px]" title={clip.filename}>
                            {clip.filename}
                          </span>
                          <span className="font-mono text-zinc-500">{clip.duration.toFixed(1)}s</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Footer folder path copy */}
                <div className="mt-5 border-t border-white/[0.06] pt-3 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-1.5 text-zinc-500 text-[11px] font-mono">
                    <span>{cat.clip_count} clips</span>
                    <span>·</span>
                    <span>{cat.total_duration.toFixed(1)}s</span>
                  </div>

                  <button
                    onClick={() => handleCopyPath(cat.folder_path)}
                    className="flex items-center gap-1 text-[11px] font-mono text-violet-400 hover:text-violet-300 transition cursor-pointer"
                  >
                    {copiedFolder === cat.folder_path ? (
                      <>
                        <CheckIcon className="h-3 w-3 text-emerald-400" />
                        <span className="text-emerald-400">Copied</span>
                      </>
                    ) : (
                      <>
                        <CopyIcon className="h-3 w-3" />
                        <span>Copy Folder</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* User Instructions & Guidelines */}
      <div className="rounded-3xl border border-white/[0.08] bg-white/[0.02] p-6 md:p-8 space-y-4">
        <h4 className="font-semibold text-sm text-white flex items-center gap-2">
          <span>💡</span>
          <span>How to populate and use Background Footage in VIRAL MACHINE</span>
        </h4>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs leading-5 text-zinc-400">
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.015] p-4">
            <span className="font-bold text-violet-300 block mb-1">1. Add Your Footage</span>
            Drop MP4, MOV, or WEBM files into any category directory under{" "}
            <code className="text-zinc-200">backend/storage/footage/</code>. Any resolution works
            (1080p, 4K, landscape or vertical).
          </div>
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.015] p-4">
            <span className="font-bold text-violet-300 block mb-1">2. Auto-Cropping & Muting</span>
            Horizontal clips are automatically centered and smart-cropped to vertical 9:16 without
            stretching. Original audio is muted so voiceovers remain crystal clear.
          </div>
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.015] p-4">
            <span className="font-bold text-violet-300 block mb-1">3. Safe Automatic Fallback</span>
            If a category has no video clips yet, the system smoothly falls back to AI or procedural
            visuals. Your production pipeline will never crash or fail due to missing footage.
          </div>
        </div>
      </div>
    </div>
  );
}
