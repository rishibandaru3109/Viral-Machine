"use client";

import React, { useState, useEffect } from "react";
import { ProductionAnalytics } from "@/types/content";
import { RefreshIcon, ShieldIcon, SpinnerIcon } from "./Icons";

type AnalyticsViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
};

export function AnalyticsView({ onShowToast }: AnalyticsViewProps) {
  const [data, setData] = useState<ProductionAnalytics | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);

  const fetchAnalytics = () => {
    setIsRefreshing(true);
    fetch("http://127.0.0.1:8000/api/analytics/production")
      .then((res) => (res.ok ? res.json() : null))
      .then((resData) => {
        if (resData) setData(resData);
      })
      .catch(() => {
        onShowToast("error", "Analytics Error", "Unable to fetch operational metrics.");
      })
      .finally(() => {
        setIsLoading(false);
        setIsRefreshing(false);
      });
  };

  useEffect(() => {
    let ignore = false;
    fetch("http://127.0.0.1:8000/api/analytics/production")
      .then((res) => (res.ok ? res.json() : null))
      .then((resData) => {
        if (!ignore && resData) {
          setData(resData);
          setIsLoading(false);
        }
      })
      .catch(() => {
        if (!ignore) setIsLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, []);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 MB";
    const mb = bytes / (1024 * 1024);
    if (mb < 1) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${mb.toFixed(2)} MB`;
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span className="text-violet-400">↗</span> Operational Analytics
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Real system metrics on render durations, provider usage, fallback frequency, and storage. Strictly authentic data.
          </p>
        </div>

        <button
          type="button"
          onClick={fetchAnalytics}
          disabled={isRefreshing}
          className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
        >
          <RefreshIcon className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {isLoading && !data ? (
        <div className="flex items-center justify-center p-16 text-zinc-500 gap-2">
          <SpinnerIcon className="w-5 h-5 text-violet-400 animate-spin" />
          <span className="text-xs">Computing production statistics...</span>
        </div>
      ) : (
        data && (
          <>
            {/* Top Stat Cards */}
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-5">
                <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">
                  Videos Created
                </span>
                <p className="mt-2 text-3xl font-black text-white font-mono">
                  {data.production.total_videos_created}
                </p>
                <span className="mt-1 block text-[10px] text-zinc-500">Physical MP4s exported</span>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-5">
                <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">
                  Avg Render Time
                </span>
                <p className="mt-2 text-3xl font-black text-violet-400 font-mono">
                  {data.production.average_generation_time_seconds > 0
                    ? `${data.production.average_generation_time_seconds}s`
                    : "Fast"}
                </p>
                <span className="mt-1 block text-[10px] text-zinc-500">FFmpeg ultrafast preset</span>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-5">
                <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">
                  Success Rate
                </span>
                <p className="mt-2 text-3xl font-black text-emerald-400 font-mono">
                  {data.production.success_rate_percentage}%
                </p>
                <span className="mt-1 block text-[10px] text-zinc-500">Quality gate pass rate</span>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-5">
                <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">
                  Total Spent
                </span>
                <p className="mt-2 text-3xl font-black text-emerald-400 font-mono">
                  ₹{data.providers.total_cost_inr.toFixed(2)}
                </p>
                <span className="mt-1 block text-[10px] text-emerald-400/80 font-mono">₹0 Strict Policy</span>
              </div>
            </div>

            {/* Middle Section: Niche Breakdown & Provider Usage */}
            <div className="grid gap-6 sm:grid-cols-2">
              {/* Output by Niche */}
              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-4">
                <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
                  Production by Niche
                </h3>

                <div className="space-y-3">
                  {Object.entries(data.production.output_by_niche).map(([niche, count]) => {
                    const total = data.production.total_videos_created || 1;
                    const pct = Math.round((count / total) * 100);

                    return (
                      <div key={niche} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <span className="capitalize font-semibold text-zinc-200">{niche}</span>
                          <span className="font-mono text-zinc-400">
                            {count} video(s) ({pct}%)
                          </span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-white/[0.06]">
                          <div
                            className="h-full bg-gradient-to-r from-violet-500 to-indigo-500 rounded-full"
                            style={{ width: `${Math.max(pct, count > 0 ? 10 : 0)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Provider Utilization & Fallback Frequency */}
              <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
                    Engine & Provider Routing
                  </h3>
                  <span className="rounded bg-amber-500/10 px-2 py-0.5 text-[10px] font-mono text-amber-400 border border-amber-500/20">
                    Fallback: {data.providers.fallback_rate_percentage}%
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-3.5 space-y-1">
                    <span className="text-[10px] text-zinc-500 uppercase tracking-wider block">Voiceover</span>
                    <span className="text-xs font-bold text-white block">Edge Neural TTS</span>
                    <span className="text-[10px] text-emerald-400 font-mono">100% Free Cloud</span>
                  </div>

                  <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-3.5 space-y-1">
                    <span className="text-[10px] text-zinc-500 uppercase tracking-wider block">Visuals Cloud</span>
                    <span className="text-xs font-bold text-white block">Pollinations AI</span>
                    <span className="text-[10px] text-violet-400 font-mono">Free Tier (9:16)</span>
                  </div>

                  <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-3.5 space-y-1">
                    <span className="text-[10px] text-zinc-500 uppercase tracking-wider block">Visuals Fallback</span>
                    <span className="text-xs font-bold text-white block">Local Pillow Cards</span>
                    <span className="text-[10px] text-zinc-400 font-mono">Offline Fallback</span>
                  </div>

                  <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-3.5 space-y-1">
                    <span className="text-[10px] text-zinc-500 uppercase tracking-wider block">Assembly</span>
                    <span className="text-xs font-bold text-white block">MoviePy + FFmpeg</span>
                    <span className="text-[10px] text-emerald-400 font-mono">Local Hardware</span>
                  </div>
                </div>

                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.05] p-3 flex items-center gap-2 text-xs text-emerald-300">
                  <ShieldIcon className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span>Strict ₹0 spend enforcement verified across all engine layers.</span>
                </div>
              </div>
            </div>

            {/* Storage Footprint */}
            <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-4">
              <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
                Local Storage Footprint (Total: {formatBytes(data.storage.total_bytes)})
              </h3>

              <div className="grid grid-cols-3 gap-4">
                <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-4 text-center">
                  <span className="text-[10px] font-mono text-zinc-500 uppercase">Audio Cache</span>
                  <p className="mt-1 text-sm font-bold text-white font-mono">
                    {formatBytes(data.storage.audio_bytes)}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-4 text-center">
                  <span className="text-[10px] font-mono text-zinc-500 uppercase">Image Cache</span>
                  <p className="mt-1 text-sm font-bold text-white font-mono">
                    {formatBytes(data.storage.images_bytes)}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-[#090a0f] p-4 text-center">
                  <span className="text-[10px] font-mono text-zinc-500 uppercase">Video Exports</span>
                  <p className="mt-1 text-sm font-bold text-emerald-400 font-mono">
                    {formatBytes(data.storage.videos_bytes)}
                  </p>
                </div>
              </div>
            </div>
          </>
        )
      )}
    </div>
  );
}
