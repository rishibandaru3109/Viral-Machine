"use client";

import React, { useState, useEffect, useCallback } from "react";
import { QueueJob, QueueSummary } from "@/types/content";
import {
  SparklesIcon,
  RefreshIcon,
  TrashIcon,
  SpinnerIcon,
  ShieldIcon,
  FilmIcon,
} from "./Icons";

type ProductionQueueViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onNavigateToVault: () => void;
};

export function ProductionQueueView({ onShowToast, onNavigateToVault }: ProductionQueueViewProps) {
  const [jobs, setJobs] = useState<QueueJob[]>([]);
  const [summary, setSummary] = useState<QueueSummary | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [operatingId, setOperatingId] = useState<string | null>(null);

  // Batch auto-generation form
  const [batchNiche, setBatchNiche] = useState<string>("horror");
  const [batchCount, setBatchCount] = useState<number>(3);
  const [batchVisualMode, setBatchVisualMode] = useState<string>("background_footage");
  const [isBatchGenerating, setIsBatchGenerating] = useState<boolean>(false);

  const fetchQueueData = useCallback(() => {
    Promise.all([
      fetch("http://127.0.0.1:8000/api/queue/list").then((res) => (res.ok ? res.json() : null)),
      fetch("http://127.0.0.1:8000/api/queue/summary").then((res) => (res.ok ? res.json() : null)),
    ])
      .then(([listData, summaryData]) => {
        if (listData && Array.isArray(listData.jobs)) {
          setJobs(listData.jobs);
        }
        if (summaryData) {
          setSummary(summaryData);
        }
      })
      .catch(() => {})
      .finally(() => {
        setIsLoading(false);
        setIsRefreshing(false);
      });
  }, []);

  useEffect(() => {
    fetchQueueData();
    // Poll every 3s if there is a running or pending job
    const interval = setInterval(() => {
      fetchQueueData();
    }, 3000);
    return () => clearInterval(interval);
  }, [fetchQueueData]);

  const handleCancel = async (jobId: string) => {
    setOperatingId(jobId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/queue/${jobId}/cancel`, {
        method: "POST",
      });
      if (!res.ok) throw new Error("Could not cancel job");
      onShowToast("info", "Job Cancelled", "Production job removed from active pipeline.");
      fetchQueueData();
    } catch {
      onShowToast("error", "Cancel Failed", "Unable to cancel job.");
    } finally {
      setOperatingId(null);
    }
  };

  const handleRetry = async (jobId: string) => {
    setOperatingId(jobId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/queue/${jobId}/retry`, {
        method: "POST",
      });
      if (!res.ok) throw new Error("Could not retry job");
      onShowToast("success", "Job Re-queued", "Job moved back to pending production queue.");
      fetchQueueData();
    } catch {
      onShowToast("error", "Retry Failed", "Unable to retry job.");
    } finally {
      setOperatingId(null);
    }
  };

  const handleDelete = async (jobId: string) => {
    setOperatingId(jobId);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/queue/${jobId}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Could not delete job record");
      onShowToast("info", "Record Removed", "Queue item cleared.");
      fetchQueueData();
    } catch {
      onShowToast("error", "Delete Failed", "Unable to delete job record.");
    } finally {
      setOperatingId(null);
    }
  };

  const handleClearCompleted = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8000/api/queue/clear-completed", {
        method: "POST",
      });
      const data = await res.json();
      onShowToast("success", "Queue Cleared", `Removed ${data.cleared || 0} completed job(s).`);
      fetchQueueData();
    } catch {
      onShowToast("error", "Error", "Failed to clear completed jobs.");
    }
  };

  const handleBatchGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsBatchGenerating(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/content/batch-generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          niche: batchNiche,
          count: batchCount,
          auto_enqueue: true,
          visual_mode: batchVisualMode,
        }),
      });
      if (!res.ok) throw new Error("Batch generation failed");
      const data = await res.json();
      onShowToast(
        "success",
        "Batch Enqueued!",
        `Generated and queued ${data.count} viral ${batchNiche} video(s) for background rendering.`
      );
      fetchQueueData();
    } catch {
      onShowToast("error", "Batch Failed", "Unable to generate batch scripts.");
    } finally {
      setIsBatchGenerating(false);
    }
  };

  const runningJob = jobs.find((j) => j.status === "running");
  const pendingJobs = jobs.filter((j) => j.status === "pending");
  const finishedJobs = jobs.filter((j) => j.status === "completed" || j.status === "failed" || j.status === "cancelled");

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span className="text-violet-400">◷</span> Autonomous Production Queue
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Background FIFO job orchestrator with automated concurrency throttling and state recovery.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => {
              setIsRefreshing(true);
              fetchQueueData();
            }}
            disabled={isRefreshing}
            className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
          >
            <RefreshIcon className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>

          <button
            type="button"
            onClick={handleClearCompleted}
            className="rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-400 hover:bg-white/[0.08] hover:text-zinc-200 transition"
          >
            Clear Finished
          </button>
        </div>
      </div>

      {/* Hardware Protection Banner */}
      <div className="rounded-2xl border border-violet-500/30 bg-gradient-to-r from-violet-500/[0.12] via-violet-500/[0.04] to-transparent p-5">
        <div className="flex items-start gap-3.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-violet-500/20 text-violet-400 border border-violet-500/30">
            <ShieldIcon className="w-5 h-5" />
          </div>
          <div className="space-y-1">
            <h4 className="text-sm font-bold text-violet-300 flex items-center gap-2">
              RTX 4050 Hardware Throttling Active
              <span className="rounded bg-violet-500/20 px-2 py-0.5 text-[10px] font-mono text-violet-300 border border-violet-500/30">
                Concurrency: 1 Job
              </span>
            </h4>
            <p className="text-xs text-zinc-400 leading-relaxed max-w-2xl">
              Video rendering (MoviePy + static FFmpeg libx264) is strictly serialized to execute one video at a time. This guarantees smooth laptop responsiveness and prevents GPU/VRAM thrashing.
            </p>
          </div>
        </div>
      </div>

      {/* Queue Metrics Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-4">
          <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">Pending</span>
          <p className="mt-2 text-2xl font-black text-amber-400 font-mono">
            {summary?.queue_counts.pending ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-4">
          <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">Rendering</span>
          <p className="mt-2 text-2xl font-black text-violet-400 font-mono flex items-center gap-2">
            {summary?.queue_counts.running ?? 0}
            {summary?.queue_counts.running ? <SpinnerIcon className="w-4 h-4 text-violet-400 animate-spin" /> : null}
          </p>
        </div>
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-4">
          <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">Completed</span>
          <p className="mt-2 text-2xl font-black text-emerald-400 font-mono">
            {summary?.queue_counts.completed ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-4">
          <span className="text-[11px] font-medium text-zinc-400 uppercase tracking-wider">Failed</span>
          <p className="mt-2 text-2xl font-black text-red-400 font-mono">
            {summary?.queue_counts.failed ?? 0}
          </p>
        </div>
      </div>

      {/* 1-Click Batch Automation Card */}
      <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-4">
        <div>
          <h3 className="text-sm font-bold text-white tracking-wide flex items-center gap-2">
            <SparklesIcon className="w-4 h-4 text-violet-400" />
            1-Click Batch Auto-Produce
          </h3>
          <p className="text-xs text-zinc-400 mt-1">
            Instantly generate multiple viral scripts across any niche and automatically send them to the background render queue with ₹0 spend.
          </p>
        </div>

        <form onSubmit={handleBatchGenerate} className="flex flex-wrap items-center gap-3">
          <select
            value={batchNiche}
            onChange={(e) => setBatchNiche(e.target.value)}
            className="rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none"
          >
            <option value="horror">Horror & Creepy Stories</option>
            <option value="drama">Reddit Drama & Confessions</option>
            <option value="brainrot">Brainrot & Chaos Speedrun</option>
            <option value="facts">Mind-Bending Facts & Mysteries</option>
            <option value="urban_legends">Urban Legends & Conspiracies</option>
            <option value="paradoxes">Science & Quantum Paradoxes</option>
          </select>

          <select
            value={batchCount}
            onChange={(e) => setBatchCount(Number(e.target.value))}
            className="rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none"
          >
            <option value={1}>1 Video</option>
            <option value={2}>2 Videos</option>
            <option value={3}>3 Videos (Standard Batch)</option>
            <option value={5}>5 Videos (Max Queue Slice)</option>
          </select>

          <select
            value={batchVisualMode}
            onChange={(e) => setBatchVisualMode(e.target.value)}
            className="rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none"
          >
            <option value="background_footage">🎞 Footage (Default)</option>
            <option value="ai_visuals">🎨 AI Visuals</option>
            <option value="hybrid">⚡ Hybrid Mode</option>
            <option value="auto">🤖 Automatic</option>
          </select>

          <button
            type="submit"
            disabled={isBatchGenerating}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-5 py-2.5 text-xs font-bold text-white shadow-lg shadow-violet-950/40 hover:from-violet-500 hover:to-indigo-500 transition disabled:opacity-50 cursor-pointer"
          >
            {isBatchGenerating ? (
              <>
                <SpinnerIcon className="w-3.5 h-3.5" />
                <span>Generating Scripts...</span>
              </>
            ) : (
              <>
                <span>Queue Batch ⚡</span>
              </>
            )}
          </button>
        </form>
      </div>

      {/* Currently Active / Rendering Job */}
      {runningJob && (
        <div className="rounded-2xl border border-violet-500/40 bg-violet-500/[0.07] p-6 shadow-2xl space-y-4">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-xs font-bold text-violet-300">
              <SpinnerIcon className="w-4 h-4 text-violet-400" />
              NOW RENDERING
            </span>
            <span className="rounded-md bg-violet-500/20 px-2 py-0.5 text-[10px] font-mono text-violet-300 uppercase">
              {runningJob.stage}
            </span>
          </div>

          <div>
            <h4 className="text-base font-bold text-white">{runningJob.title}</h4>
            <p className="text-xs text-zinc-400 mt-1">{runningJob.message}</p>
          </div>

          {/* Progress Bar */}
          <div className="space-y-1.5">
            <div className="flex justify-between text-[11px] font-mono text-zinc-400">
              <span>Stage: {runningJob.stage}</span>
              <span>{runningJob.progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-white/[0.08]">
              <div
                className="h-full bg-gradient-to-r from-violet-500 to-indigo-500 transition-all duration-300"
                style={{ width: `${Math.max(runningJob.progress, 15)}%` }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Pending Queue List */}
      <div className="space-y-4">
        <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
          Pending in Queue ({pendingJobs.length})
        </h3>

        {isLoading && jobs.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.015] p-8 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
            <SpinnerIcon className="w-4 h-4 text-violet-400 animate-spin" />
            <span>Loading production queue...</span>
          </div>
        ) : pendingJobs.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.015] p-8 text-center text-xs text-zinc-500">
            No pending jobs. Use the batch generator above or send a script from the Content Factory!
          </div>
        ) : (
          <div className="space-y-2.5">
            {pendingJobs.map((job) => (
              <div
                key={job.id}
                className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-white/[0.06] bg-[#0c0d12] p-4 transition hover:border-white/[0.12]"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-amber-500/10 px-2 py-0.5 text-[10px] font-mono font-bold text-amber-400 border border-amber-500/20">
                      QUEUED
                    </span>
                    <span className="text-xs font-bold text-white">{job.title}</span>
                  </div>
                  <p className="text-[11px] text-zinc-500 font-mono">
                    Niche: {job.niche} • Preset: {job.resolution_preset} • Voice: {job.voice_id || "auto"}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => handleCancel(job.id)}
                  disabled={operatingId === job.id}
                  className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-1.5 text-[11px] font-semibold text-red-300 hover:bg-red-500/20 transition disabled:opacity-50 self-start sm:self-auto"
                >
                  Cancel
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Finished / Historical Jobs */}
      {finishedJobs.length > 0 && (
        <div className="space-y-4 pt-4 border-t border-white/[0.07]">
          <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
            Completed & History ({finishedJobs.length})
          </h3>

          <div className="space-y-2.5">
            {finishedJobs.slice(0, 8).map((job) => {
              const isCompleted = job.status === "completed";
              const isFailed = job.status === "failed";

              return (
                <div
                  key={job.id}
                  className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-white/[0.06] bg-[#0c0d12] p-4 transition"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] font-mono font-bold border ${
                          isCompleted
                            ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                            : isFailed
                            ? "bg-red-500/10 text-red-400 border-red-500/20"
                            : "bg-zinc-500/10 text-zinc-400 border-zinc-500/20"
                        }`}
                      >
                        {job.status.toUpperCase()}
                      </span>
                      <span className="text-xs font-semibold text-zinc-200">{job.title}</span>
                    </div>

                    <p className="text-[11px] text-zinc-500 font-mono">
                      {isCompleted && job.execution_time_seconds
                        ? `Rendered in ${job.execution_time_seconds}s • `
                        : ""}
                      {job.message}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 self-start sm:self-auto">
                    {isCompleted && (
                      <button
                        type="button"
                        onClick={onNavigateToVault}
                        className="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[11px] font-semibold text-emerald-300 hover:bg-emerald-500/20 transition"
                      >
                        <FilmIcon className="w-3.5 h-3.5" />
                        <span>View in Vault</span>
                      </button>
                    )}

                    {isFailed && (
                      <button
                        type="button"
                        onClick={() => handleRetry(job.id)}
                        disabled={operatingId === job.id}
                        className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-[11px] font-semibold text-amber-300 hover:bg-amber-500/20 transition disabled:opacity-50"
                      >
                        Retry
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => handleDelete(job.id)}
                      disabled={operatingId === job.id}
                      className="rounded-lg p-1.5 text-zinc-500 hover:text-red-400 transition"
                      title="Delete record"
                    >
                      <TrashIcon className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
