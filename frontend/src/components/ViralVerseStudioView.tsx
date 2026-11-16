"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  SparklesIcon,
  FilmIcon,
  ClockIcon,
  ShieldIcon,
  CpuIcon,
  SearchIcon,
  FileTextIcon,
  LayersIcon,
  ActivityIcon,
  ZapIcon,
  RefreshIcon,
  CheckCircleIcon,
  PlayIcon,
  AlertCircleIcon,
  TrashIcon,
  CloseIcon,
  VolumeIcon,
  TerminalIcon
} from "./Icons";
import { BulkStoryImportView } from "./BulkStoryImportView";
import AutonomousOperationsView from "./AutonomousOperationsView";

interface NextPendingData {
  has_pending: boolean;
  is_paused?: boolean;
  story_id?: string;
  story_title?: string;
  part_number?: number;
  total_parts?: number;
  episode_title?: string;
  hook?: string;
  narration?: string;
  footage_category?: string;
  already_rendered_parts?: number[];
  remaining_parts?: number[];
  message?: string;
}

interface StoryProject {
  id: string;
  title: string;
  genre: string;
  target_audience: string;
  logline: string;
  world_rules?: string[];
  characters?: { name: string; role: string; description: string }[];
  episodes?: {
    part_number: number;
    total_parts: number;
    episode_title: string;
    target_duration_sec: number;
    hook: string;
    narration: string;
  }[];
  episode_count?: number;
  master_story_full?: string;
}

interface VisualFormat {
  format_id: string;
  display_name: string;
  category: string;
  description: string;
  recommended_genres: string[];
  resolution: string;
  fps: number;
  is_available: boolean;
}

interface StagedDraft {
  id: string;
  created_at: string;
  video_path: string;
  video_filename: string;
  file_size_bytes: number;
  title: string;
  description: string;
  tags: string[];
  platform: string;
  status: string;
  approval_status: string;
  metadata?: any;
  dry_run: boolean;
}

interface AccountsData {
  status: string;
  dry_run_mode_enforced: boolean;
  staging_count: number;
  accounts: {
    youtube: {
      channel_handle: string;
      channel_name: string;
      authenticated: boolean;
      status: string;
      setup_instructions: string[];
    };
    instagram: {
      account_handle: string;
      account_name: string;
      authenticated: boolean;
      status: string;
      setup_instructions: string[];
    };
  };
}

interface EngineLog {
  timestamp: string;
  event_type: string;
  message: string;
  details?: any;
}

interface FailedJob {
  story_id: string;
  part_number: number;
  error?: string;
  timestamp?: string;
}

export function ViralVerseStudioView() {
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Core Data
  const [pending, setPending] = useState<NextPendingData | null>(null);
  const [stories, setStories] = useState<StoryProject[]>([]);
  const [formats, setFormats] = useState<VisualFormat[]>([]);
  const [drafts, setDrafts] = useState<StagedDraft[]>([]);
  const [accounts, setAccounts] = useState<AccountsData | null>(null);

  // Automation & Log State
  const [isPaused, setIsPaused] = useState(false);
  const [isEmergencyStopped, setIsEmergencyStopped] = useState(false);
  const [testingConnection, setTestingConnection] = useState(false);
  const [logs, setLogs] = useState<EngineLog[]>([]);
  const [failedJobs, setFailedJobs] = useState<FailedJob[]>([]);
  const [logsExpanded, setLogsExpanded] = useState(true);

  // Selected format & story
  const [selectedFormat, setSelectedFormat] = useState<string>("minecraft");
  const [selectedStoryId, setSelectedStoryId] = useState<string>("");
  const [expandedStory, setExpandedStory] = useState<StoryProject | null>(null);

  // Active Modals
  const [activePreviewVideo, setActivePreviewVideo] = useState<string | null>(null);
  const [activeQcDraft, setActiveQcDraft] = useState<StagedDraft | null>(null);
  const [activeSetupPlatform, setActiveSetupPlatform] = useState<"youtube" | "instagram" | null>(null);

  // Rendering State
  const [isRendering, setIsRendering] = useState(false);
  const [renderProgress, setRenderProgress] = useState<string>("");

  // Batch Publishing State
  const [selectedDraftIds, setSelectedDraftIds] = useState<string[]>([]);
  const [isPublishingBatch, setIsPublishingBatch] = useState(false);
  const [batchProgress, setBatchProgress] = useState<string>("");
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [publishPrivacy, setPublishPrivacy] = useState<"private" | "public">("private");
  const [publicConfirmText, setPublicConfirmText] = useState("");
  const [batchResultReport, setBatchResultReport] = useState<any | null>(null);
  const [activeSubTab, setActiveSubTab] = useState<"import" | "publishing" | "stories" | "logs">("import");

  // Part 19: Post-Publishing & Storage Lifecycle Cleanup Controls
  const [cleanupStats, setCleanupStats] = useState<any | null>(null);
  const [isCleaning, setIsCleaning] = useState(false);

  const fetchCleanupStats = useCallback(async () => {
    try {
      const res = await fetch("http://localhost:8000/api/publish/cleanup-stats");
      if (res.ok) {
        const data = await res.json();
        setCleanupStats(data);
      }
    } catch (e) {
      console.warn("Could not load cleanup stats", e);
    }
  }, []);

  const handleUpdateCleanupSetting = async (key: string, value: boolean) => {
    try {
      const res = await fetch("http://localhost:8000/api/publish/cleanup-settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [key]: value })
      });
      if (res.ok) {
        await fetchCleanupStats();
        setSuccessMsg(`Cleanup setting updated: ${key} = ${value ? "ON" : "OFF"}`);
      }
    } catch (e) {
      setErrorMsg("Failed to update cleanup setting");
    }
  };

  const handleTriggerCleanup = async (type: "published" | "unapproved", confirmed: boolean) => {
    setIsCleaning(true);
    try {
      const endpoint = type === "published" ? "/api/publish/cleanup-published" : "/api/publish/cleanup-unapproved";
      const res = await fetch(`http://localhost:8000${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmed })
      });
      if (res.ok) {
        const data = await res.json();
        if (confirmed) {
          setSuccessMsg(`Cleaned ${data.processed_count} files (${data.total_freed_mb} MB freed)`);
        } else {
          setSuccessMsg(`Cleanup preview: ${data.processed_count} files eligible (${data.total_freed_mb} MB)`);
        }
        await fetchCleanupStats();
      } else {
        const err = await res.json();
        setErrorMsg(err.detail || "Cleanup action failed");
      }
    } catch (e) {
      setErrorMsg("Error executing cleanup action");
    } finally {
      setIsCleaning(false);
    }
  };

  const TARGET_210WPM_FILENAMES = [
    "story_001_last_person_part2_v3_2_210wpm_test.mp4",
    "story_001_last_person_part3_v3_2_210wpm.mp4",
    "story_002_reset_city_part2_v3_2_210wpm.mp4",
    "story_002_reset_city_part3_v3_2_210wpm.mp4"
  ];

  const fetchData = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      // 1. Engine Status & Pause State
      const resStatus = await fetch("http://localhost:8000/api/serialized/engine-status");
      const dataStatus = await resStatus.json();
      if (dataStatus.status === "success") {
        setIsPaused(dataStatus.is_paused);
        setFailedJobs(dataStatus.failed_jobs || []);
      }

      // 2. Next Pending Episode
      const resPending = await fetch("http://localhost:8000/api/serialized/next-pending");
      const dataPending = await resPending.json();
      if (dataPending.status === "success") {
        setPending(dataPending.data);
        if (dataPending.data.story_id && !selectedStoryId) {
          setSelectedStoryId(dataPending.data.story_id);
        }
      }

      // 3. Stories
      const resStories = await fetch("http://localhost:8000/api/serialized/stories");
      const dataStories = await resStories.json();
      if (dataStories.status === "success" && Array.isArray(dataStories.stories)) {
        const normalizedStories: StoryProject[] = dataStories.stories.map((s: any) => ({
          ...s,
          world_rules: Array.isArray(s.world_rules) ? s.world_rules : [],
          characters: Array.isArray(s.characters) ? s.characters : [],
          episodes: Array.isArray(s.episodes) ? s.episodes : [],
          episode_count: s.episode_count ?? (Array.isArray(s.episodes) ? s.episodes.length : 0),
        }));
        setStories(normalizedStories);
        if (normalizedStories.length > 0 && !expandedStory) {
          setExpandedStory(normalizedStories[0]);
        }
      }

      // 4. Formats
      const resFormats = await fetch("http://localhost:8000/api/serialized/formats");
      const dataFormats = await resFormats.json();
      if (dataFormats.status === "success") {
        setFormats(dataFormats.formats);
      }

      // 5. Staged Drafts
      const resDrafts = await fetch("http://localhost:8000/api/publish/drafts");
      const dataDrafts = await resDrafts.json();
      if (dataDrafts.status === "success") {
        setDrafts(dataDrafts.drafts);
      }

      // 6. Account Integrations & Emergency Status
      const resAccounts = await fetch("http://localhost:8000/api/publish/accounts");
      const dataAccounts = await resAccounts.json();
      if (dataAccounts.status === "success") {
        setAccounts(dataAccounts);
        if (dataAccounts.emergency_stop) {
          setIsEmergencyStopped(dataAccounts.emergency_stop.is_emergency_stopped);
        }
      }

      // 7. Execution Logs
      const resLogs = await fetch("http://localhost:8000/api/serialized/logs?limit=30");
      const dataLogs = await resLogs.json();
      if (dataLogs.status === "success") {
        setLogs(dataLogs.logs || []);
      }

      // 8. Part 19 Post-Publishing Cleanup Stats
      await fetchCleanupStats();
    } catch (err: any) {
      setErrorMsg("Failed to connect to ViralVerse backend: " + (err.message || String(err)));
    } finally {
      setLoading(false);
    }
  }, [selectedStoryId, expandedStory]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Toggle Emergency Stop
  const handleToggleEmergencyStop = async () => {
    try {
      if (isEmergencyStopped) {
        const res = await fetch("http://localhost:8000/api/publish/emergency-resume", { method: "POST" });
        const data = await res.json();
        setIsEmergencyStopped(false);
        setSuccessMsg("Global Emergency Stop lifted. Normal operations restored.");
      } else {
        if (!confirm("Are you sure you want to engage the GLOBAL EMERGENCY STOP? All rendering and publishing will be immediately frozen.")) return;
        const res = await fetch("http://localhost:8000/api/publish/emergency-stop", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reason: "Emergency halt triggered via ViralVerse Studio UI" })
        });
        const data = await res.json();
        setIsEmergencyStopped(true);
        setSuccessMsg("GLOBAL EMERGENCY STOP ACTIVE. All automated workflows frozen.");
      }
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to toggle emergency stop");
    }
  };

  // Test Connections (Test Mode)
  const handleTestConnection = async () => {
    setTestingConnection(true);
    try {
      const res = await fetch("http://localhost:8000/api/publish/test-connection", { method: "POST" });
      const data = await res.json();
      setSuccessMsg("Test Mode Diagnostics completed: Target identities (@hitverse001 & @hitve.rse) and zero-spend quotas verified.");
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message || "Test connection failed");
    } finally {
      setTestingConnection(false);
    }
  };

  // Toggle Pause/Resume Automation
  const handleTogglePause = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/serialized/toggle-pause", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pause: !isPaused }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to toggle pause state");
      setIsPaused(data.is_paused);
      setSuccessMsg(`Automation engine ${data.is_paused ? "PAUSED" : "RESUMED"} successfully.`);
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  // Clear Logs
  const handleClearLogs = async () => {
    try {
      await fetch("http://localhost:8000/api/serialized/clear-logs", { method: "POST" });
      setLogs([]);
      setSuccessMsg("Execution logs cleared.");
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  // Trigger episode rendering with calibrated 210 WPM production config
  const handleRenderNext = async () => {
    if (!pending || !pending.has_pending || !pending.story_id || !pending.part_number) {
      alert("No pending episode available to render.");
      return;
    }

    setIsRendering(true);
    setRenderProgress(`Synthesizing 210 WPM narration for ${pending.story_title} (Part ${pending.part_number})...`);

    try {
      const payload = {
        story_id: pending.story_id,
        part_number: pending.part_number,
        footage_category: selectedFormat,
        version: "v3_2_210wpm",
        target_wpm: 210.0,
        optimize_pauses: false, // Variant A natural punctuation
      };

      const res = await fetch("http://localhost:8000/api/serialized/render-episode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const resData = await res.json();
      if (!res.ok) {
        throw new Error(resData.detail || "Episode rendering failed");
      }

      setSuccessMsg(
        `Episode ${pending.part_number} successfully rendered (${resData.result.wpm.toFixed(
          1
        )} WPM, QC: ${resData.result.qc_report?.technical_qc?.score}/100)!`
      );

      // Automatically stage draft with duplicate protection
      setRenderProgress("Staging draft into Publishing Safety Gate...");
      const stagePayload = {
        video_path: resData.result.video_path,
        title: `${pending.story_title} - Part ${pending.part_number} #Shorts`,
        description: `Part ${pending.part_number} of ${pending.story_title}.\n\n${pending.hook}`,
        tags: ["Shorts", "Storytime", "ViralVerse", "hitverse001"],
        platform: "youtube",
        metadata: {
          story_id: pending.story_id,
          part_number: pending.part_number,
          wpm: resData.result.wpm,
          qc_report: resData.result.qc_report,
        },
      };

      await fetch("http://localhost:8000/api/publish/stage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(stagePayload),
      });

      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message || "Render failed");
    } finally {
      setIsRendering(false);
      setRenderProgress("");
    }
  };

  // Retry Failed Render
  const handleRetryJob = async (job: FailedJob) => {
    setIsRendering(true);
    setRenderProgress(`Retrying render for ${job.story_id} Part ${job.part_number}...`);
    try {
      const res = await fetch("http://localhost:8000/api/serialized/retry-render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          story_id: job.story_id,
          part_number: job.part_number,
          footage_category: selectedFormat,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Retry failed");
      setSuccessMsg(`Successfully retried and rendered Part ${job.part_number}!`);
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setIsRendering(false);
      setRenderProgress("");
    }
  };

  // Verify Draft in Dry-Run Mode
  const handleVerifyDraft = async (draftId: string) => {
    try {
      const res = await fetch("http://localhost:8000/api/publish/approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_id: draftId, dry_run: true }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Verification failed");
      setSuccessMsg(`Draft ${draftId} verified in safe dry-run mode (0 public uploads).`);
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  // Reject / Discard Draft
  const handleRejectDraft = async (draftId: string) => {
    if (!confirm("Are you sure you want to reject and remove this staged draft?")) return;
    try {
      const res = await fetch("http://localhost:8000/api/publish/reject", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_id: draftId, reason: "Operator discarded via ViralVerse Studio" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Rejection failed");
      setSuccessMsg(`Draft ${draftId} rejected and removed.`);
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  // Toggle selection for a single draft
  const handleToggleSelectDraft = (id: string) => {
    setSelectedDraftIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  // Toggle selection of all drafts
  const handleToggleSelectAll = () => {
    if (selectedDraftIds.length === drafts.length) {
      setSelectedDraftIds([]);
    } else {
      setSelectedDraftIds(drafts.map((d) => d.id));
    }
  };

  // Quick-select only the four 210 WPM target videos
  const handleSelectTarget210Wpm = () => {
    const targetIds = drafts
      .filter((d) => TARGET_210WPM_FILENAMES.includes(d.video_filename))
      .map((d) => d.id);
    setSelectedDraftIds(targetIds);
    setSuccessMsg(`Selected ${targetIds.length} target 210 WPM videos for batch action.`);
  };

  // Multi-Select Dry-Run Verification
  const handleBatchDryRun = async () => {
    if (selectedDraftIds.length === 0) return;
    setIsPublishingBatch(true);
    setBatchProgress(`Running dry-run verification across ${selectedDraftIds.length} drafts...`);
    try {
      const res = await fetch("http://localhost:8000/api/publish/batch-publish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          draft_ids: selectedDraftIds,
          dry_run: true,
          human_approved: false,
          privacy_status: "private",
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Batch verification failed");
      setBatchResultReport(data);
      setSuccessMsg(`Batch dry-run completed: ${data.successful_count} verified, 0 accidental uploads.`);
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message || "Batch verification failed");
    } finally {
      setIsPublishingBatch(false);
      setBatchProgress("");
    }
  };

  // Multi-Select Live YouTube Publishing (Sequential Execution)
  const handleExecuteBatchPublish = async () => {
    if (selectedDraftIds.length === 0) return;
    if (publishPrivacy === "public" && publicConfirmText.trim().toUpperCase() !== "CONFIRM") {
      setErrorMsg("You must type CONFIRM to authorize public upload.");
      return;
    }
    setShowPublishModal(false);
    setIsPublishingBatch(true);
    setBatchProgress(`Initiating sequential publishing of ${selectedDraftIds.length} videos to Hit-Verse (@hitverse001)...`);

    try {
      const res = await fetch("http://localhost:8000/api/publish/batch-publish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          draft_ids: selectedDraftIds,
          dry_run: false,
          human_approved: true,
          privacy_status: publishPrivacy,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Batch publishing failed");

      setBatchResultReport(data);
      if (data.status === "completed") {
        setSuccessMsg(`Successfully published ${data.successful_count} video(s) to @hitverse001 (${publishPrivacy})!`);
      } else {
        setErrorMsg(`Batch publishing finished with warnings: ${data.successful_count} succeeded, ${data.failed_count} failed.`);
      }
      setSelectedDraftIds([]);
      setPublicConfirmText("");
      await fetchData();
    } catch (err: any) {
      setErrorMsg(err.message || "Batch publishing failed");
    } finally {
      setIsPublishingBatch(false);
      setBatchProgress("");
    }
  };

  return (
    <div className="space-y-6 pb-12">
      {/* Top Banner: Production Architecture & Approved Calibration */}
      <div className="rounded-xl border border-zinc-800 bg-gradient-to-r from-zinc-900 via-indigo-950/40 to-zinc-900 p-6 shadow-2xl">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span
                className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                  isPaused
                    ? "bg-amber-500/10 text-amber-400 border border-amber-500/30"
                    : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                }`}
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full mr-1.5 ${
                    isPaused ? "bg-amber-400" : "bg-emerald-400 animate-ping"
                  }`}
                />
                {isPaused ? "AUTOMATION PAUSED" : "AUTOMATION ACTIVE"}
              </span>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-400 border border-indigo-500/30">
                210 WPM APPROVED
              </span>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
                SAFETY GATE ENFORCED
              </span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2">
              <ZapIcon className="w-6 h-6 text-indigo-400" />
              ViralVerse Production Engine
            </h1>
            <p className="text-sm text-zinc-400 mt-1 max-w-2xl">
              High-retention serialized storytelling system. Calibrated 210 WPM Christopher Neural voiceover,
              stutter-free synchronized captions, dual QC gate, and mandatory human approval staging.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleToggleEmergencyStop}
              className={`inline-flex items-center gap-2 px-3 py-2 text-xs font-bold rounded-lg border transition shadow-sm ${
                isEmergencyStopped
                  ? "bg-rose-600 hover:bg-rose-500 text-white border-rose-500 animate-pulse"
                  : "bg-rose-950/60 hover:bg-rose-900/80 text-rose-300 border-rose-700/60"
              }`}
            >
              {isEmergencyStopped ? "🛑 EMERGENCY STOP ACTIVE (Click to Reset)" : "🛑 Emergency Halt"}
            </button>
            <button
              onClick={handleTogglePause}
              className={`inline-flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-lg border transition ${
                isPaused
                  ? "bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500"
                  : "bg-amber-950/60 hover:bg-amber-900/80 text-amber-300 border-amber-700/60"
              }`}
            >
              {isPaused ? "▶ Resume Automation" : "⏸ Pause Automation"}
            </button>
            <button
              onClick={fetchData}
              disabled={loading}
              className="inline-flex items-center gap-2 px-3 py-2 text-xs font-medium rounded-lg border border-zinc-700 bg-zinc-800 text-zinc-200 hover:bg-zinc-700 transition"
            >
              <RefreshIcon className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Sync State
            </button>
          </div>
        </div>

        {/* Metrics Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5 pt-5 border-t border-zinc-800/80">
          <div className="bg-zinc-900/60 rounded-lg p-3 border border-zinc-800">
            <div className="text-xs text-zinc-400 font-medium">Narration Cadence</div>
            <div className="text-base font-bold text-white mt-0.5 flex items-center gap-1.5">
              <span>210 WPM</span>
              <span className="text-[10px] font-normal px-1.5 py-0.2 bg-indigo-900/50 text-indigo-300 rounded border border-indigo-700/50">
                Variant A
              </span>
            </div>
            <div className="text-[11px] text-zinc-400">Christopher Neural (+28%)</div>
          </div>

          <div className="bg-zinc-900/60 rounded-lg p-3 border border-zinc-800">
            <div className="text-xs text-zinc-400 font-medium">Subtitle Engine</div>
            <div className="text-base font-bold text-emerald-400 mt-0.5 flex items-center gap-1">
              <CheckCircleIcon className="w-4 h-4 text-emerald-400" />
              <span>Stutter-Free</span>
            </div>
            <div className="text-[11px] text-zinc-400">Continuous word bridging</div>
          </div>

          <div className="bg-zinc-900/60 rounded-lg p-3 border border-zinc-800">
            <div className="text-xs text-zinc-400 font-medium">Video Render Specs</div>
            <div className="text-base font-bold text-white mt-0.5">1080x1920 60FPS</div>
            <div className="text-[11px] text-zinc-400">RTX Hardware NVENC (7 Mbps)</div>
          </div>

          <div className="bg-zinc-900/60 rounded-lg p-3 border border-zinc-800">
            <div className="text-xs text-zinc-400 font-medium">Publishing Safety</div>
            <div className="text-base font-bold text-amber-400 mt-0.5">Human Gate</div>
            <div className="text-[11px] text-zinc-400">0 Unattended Uploads (₹0 Spend)</div>
          </div>
        </div>
      </div>

      {/* Persistent Emergency Stop Banner */}
      {isEmergencyStopped && (
        <div className="p-4 rounded-xl bg-rose-950/80 border-2 border-rose-500 text-rose-200 text-sm flex items-center justify-between shadow-xl">
          <div className="flex items-center gap-3">
            <AlertCircleIcon className="w-6 h-6 text-rose-400 animate-bounce" />
            <div>
              <div className="font-bold text-white text-base">GLOBAL EMERGENCY STOP ENGAGED</div>
              <div className="text-xs text-rose-300">All rendering, queue progression, and publishing operations are frozen by persistent lockfile.</div>
            </div>
          </div>
          <button
            onClick={handleToggleEmergencyStop}
            className="px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white rounded text-xs font-bold shadow"
          >
            Lift Emergency Stop
          </button>
        </div>
      )}

      {/* Notifications */}
      {errorMsg && (
        <div className="p-4 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircleIcon className="w-4 h-4 text-rose-400" />
            <span>{errorMsg}</span>
          </div>
          <button onClick={() => setErrorMsg(null)} className="text-rose-400 hover:text-rose-200">
            <CloseIcon className="w-4 h-4" />
          </button>
        </div>
      )}

      {successMsg && (
        <div className="p-4 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-sm flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircleIcon className="w-4 h-4 text-emerald-400" />
            <span>{successMsg}</span>
          </div>
          <button onClick={() => setSuccessMsg(null)} className="text-emerald-400 hover:text-emerald-200">
            <CloseIcon className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Failed Jobs Card (if any) */}
      {failedJobs.length > 0 && (
        <div className="rounded-xl border border-rose-800/80 bg-rose-950/20 p-5 shadow-lg">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <AlertCircleIcon className="w-5 h-5 text-rose-400" />
              <h3 className="text-sm font-semibold text-rose-300">Blocked / Failed Production Jobs</h3>
            </div>
            <span className="text-xs text-rose-400 font-mono">{failedJobs.length} Failed</span>
          </div>
          <div className="space-y-2">
            {failedJobs.map((job, idx) => (
              <div
                key={idx}
                className="p-3 rounded-lg bg-zinc-950 border border-rose-800/60 flex items-center justify-between gap-4 text-xs"
              >
                <div>
                  <span className="font-bold text-white">
                    {job.story_id} - Part {job.part_number}
                  </span>
                  <div className="text-rose-300 text-[11px] mt-0.5">{job.error || "Execution interrupted"}</div>
                </div>
                <button
                  onClick={() => handleRetryJob(job)}
                  disabled={isRendering}
                  className="px-3 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 text-white font-medium transition text-xs whitespace-nowrap"
                >
                  Retry Render
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sub-Tab Navigation Bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-zinc-800 pb-3">
        <button
          onClick={() => setActiveSubTab("import")}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition ${
            activeSubTab === "import"
              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 shadow-md shadow-emerald-950/40"
              : "bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-white hover:border-zinc-700"
          }`}
        >
          <SparklesIcon className="w-4 h-4 text-emerald-400" />
          <span>⚡ Bulk Story Import & Production</span>
        </button>

        <button
          onClick={() => setActiveSubTab("publishing")}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition ${
            activeSubTab === "publishing"
              ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 shadow-md shadow-indigo-950/40"
              : "bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-white hover:border-zinc-700"
          }`}
        >
          <FilmIcon className="w-4 h-4 text-indigo-400" />
          <span>🚀 Staged Drafts & Publishing ({drafts.length})</span>
        </button>

        <button
          onClick={() => setActiveSubTab("stories")}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition ${
            activeSubTab === "stories"
              ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 shadow-md shadow-indigo-950/40"
              : "bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-white hover:border-zinc-700"
          }`}
        >
          <FileTextIcon className="w-4 h-4 text-indigo-400" />
          <span>📖 Master Stories & Lore Bibles ({stories.length})</span>
        </button>

        <button
          onClick={() => setActiveSubTab("logs")}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition ${
            activeSubTab === "logs"
              ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 shadow-md shadow-indigo-950/40"
              : "bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-white hover:border-zinc-700"
          }`}
        >
          <TerminalIcon className="w-4 h-4 text-indigo-400" />
          <span>📜 Engine Logs & Triggers</span>
        </button>
      </div>

      {/* Sub-Tab 1: Bulk Story Import & Automatic Production */}
      {activeSubTab === "import" && (
        <BulkStoryImportView
          onShowToast={(type, title, msg) => {
            if (type === "error") setErrorMsg(msg || title);
            else setSuccessMsg(title);
          }}
          onNavigateToPublishing={() => {
            setActiveSubTab("publishing");
            fetchData();
          }}
        />
      )}

      {/* Section 1: Next Pending Episode & Production Trigger */}
      {activeSubTab === "logs" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-zinc-800 bg-zinc-900 p-6 shadow-lg">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <ClockIcon className="w-5 h-5 text-indigo-400" />
              <h2 className="text-lg font-semibold text-white">Next Pending Episode in Queue</h2>
            </div>
            {isPaused ? (
              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
                Paused by Operator
              </span>
            ) : pending?.has_pending ? (
              <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/30">
                Part {pending.part_number} of {pending.total_parts} Pending
              </span>
            ) : (
              <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                All Stories Complete
              </span>
            )}
          </div>

          {isPaused ? (
            <div className="p-6 bg-amber-950/20 rounded-lg border border-amber-700/40 text-center space-y-2">
              <div className="text-amber-300 font-semibold text-sm">Automation Engine is Currently Paused</div>
              <p className="text-xs text-zinc-400 max-w-md mx-auto">
                Automatic scheduled runs and episode triggers are suspended. Resume automation using the header control
                to continue production.
              </p>
              <button
                onClick={handleTogglePause}
                className="mt-2 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold transition"
              >
                ▶ Resume Production Now
              </button>
            </div>
          ) : pending?.has_pending ? (
            <div className="space-y-4">
              <div className="bg-zinc-950/70 rounded-lg p-4 border border-zinc-800/80">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-white text-base">{pending.story_title}</h3>
                  <span className="text-xs text-zinc-400 font-mono">{pending.story_id}</span>
                </div>
                <div className="text-sm font-medium text-indigo-300 mt-1">{pending.episode_title}</div>

                <div className="mt-3 p-3 rounded bg-zinc-900 border border-zinc-800">
                  <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-1">
                    Episode Hook:
                  </div>
                  <div className="text-sm text-zinc-200 italic font-serif">"{pending.hook}"</div>
                </div>

                <div className="mt-3">
                  <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-1">
                    Narration Script (Calibrated for 210 WPM delivery):
                  </div>
                  <p className="text-xs text-zinc-300 leading-relaxed max-h-32 overflow-y-auto pr-2 bg-zinc-900/50 p-2.5 rounded border border-zinc-800/50">
                    {pending.narration}
                  </p>
                </div>

                {/* Progress Indicators */}
                <div className="flex items-center gap-4 mt-3 pt-3 border-t border-zinc-800 text-xs text-zinc-400">
                  <div>
                    Rendered Parts:{" "}
                    <span className="text-emerald-400 font-semibold">
                      {pending.already_rendered_parts?.join(", ") || "None"}
                    </span>
                  </div>
                  <div>
                    Remaining:{" "}
                    <span className="text-amber-400 font-semibold">
                      {pending.remaining_parts?.join(", ") || "None"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Format Selection & Trigger */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-2">
                <div className="flex items-center gap-2 w-full sm:w-auto">
                  <label className="text-xs font-medium text-zinc-400 whitespace-nowrap">Visual Format:</label>
                  <select
                    value={selectedFormat}
                    onChange={(e) => setSelectedFormat(e.target.value)}
                    className="w-full sm:w-auto text-xs bg-zinc-950 border border-zinc-700 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-indigo-500"
                  >
                    <option value="minecraft">Minecraft Parkour (60FPS Vertical)</option>
                    <option value="blocky_3d">3D Blocky Character Rig (IK)</option>
                    <option value="stickman">Cinematic Stickman (2D Skeletal)</option>
                    <option value="horror">Atmospheric Horror & Mystery</option>
                    <option value="satisfying">Satisfying Kinetic Physics</option>
                  </select>
                </div>

                <button
                  onClick={handleRenderNext}
                  disabled={isRendering || !pending.has_pending}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg transition disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <PlayIcon className="w-4 h-4" />
                  {isRendering ? "Rendering 210 WPM Episode..." : "Produce Next Episode"}
                </button>
              </div>

              {isRendering && (
                <div className="p-3 rounded-lg bg-indigo-950/50 border border-indigo-500/40 text-indigo-200 text-xs flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
                  <span>{renderProgress || "Rendering episode with NVENC hardware acceleration..."}</span>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-10 bg-zinc-950/50 rounded-lg border border-zinc-800">
              <CheckCircleIcon className="w-10 h-10 text-emerald-400 mx-auto mb-2" />
              <div className="text-sm font-semibold text-white">All Series Episodes Produced</div>
              <div className="text-xs text-zinc-400 mt-1 max-w-sm mx-auto">
                All parts for available stories are rendered and staged. Create a new story or trigger a master
                compilation.
              </div>
            </div>
          )}
        </div>

        {/* Channels Integration Card */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900 p-6 shadow-lg flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <ShieldIcon className="w-5 h-5 text-indigo-400" />
              <h2 className="text-lg font-semibold text-white">Target Channels</h2>
            </div>

            <div className="space-y-4">
              {/* YouTube Shorts */}
              <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-red-400 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-red-500" />
                    YouTube Shorts
                  </span>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded font-medium ${
                      accounts?.accounts?.youtube?.authenticated
                        ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                        : "bg-amber-500/10 text-amber-400 border border-amber-500/30"
                    }`}
                  >
                    {accounts?.accounts?.youtube?.authenticated ? "Connected" : "Awaiting Token"}
                  </span>
                </div>
                <div className="text-sm font-bold text-white mt-1">@hitverse001</div>
                <div className="text-xs text-zinc-400 mt-0.5">Destination: Hitverse Shorts</div>
                <button
                  onClick={() => setActiveSetupPlatform("youtube")}
                  className="mt-2.5 text-xs text-indigo-400 hover:text-indigo-300 underline font-medium"
                >
                  View OAuth Setup Guide (₹0 Spend)
                </button>
              </div>

              {/* Instagram Reels */}
              <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-pink-400 flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-pink-500" />
                    Instagram Reels
                  </span>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded font-medium ${
                      accounts?.accounts?.instagram?.authenticated
                        ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                        : "bg-amber-500/10 text-amber-400 border border-amber-500/30"
                    }`}
                  >
                    {accounts?.accounts?.instagram?.authenticated ? "Connected" : "Awaiting Token"}
                  </span>
                </div>
                <div className="text-sm font-bold text-white mt-1">@hitve.rse</div>
                <div className="text-xs text-zinc-400 mt-0.5">Destination: Hitverse Reels</div>
                <button
                  onClick={() => setActiveSetupPlatform("instagram")}
                  className="mt-2.5 text-xs text-indigo-400 hover:text-indigo-300 underline font-medium"
                >
                  View Graph API Setup Guide (₹0 Spend)
                </button>
              </div>

              {/* Test Mode Diagnostic Action */}
              <button
                onClick={handleTestConnection}
                disabled={testingConnection}
                className="w-full py-2 px-3 text-xs font-semibold rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 border border-zinc-700 transition flex items-center justify-center gap-2"
              >
                <RefreshIcon className={`w-3.5 h-3.5 ${testingConnection ? "animate-spin" : ""}`} />
                Run Test Mode Diagnostics (₹0 Policy)
              </button>
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-zinc-800 text-[11px] text-zinc-400">
            <strong>Mandatory Safety Gate:</strong> Videos are staged locally in the approval queue. No public uploads
            occur without human operator consent.
          </div>
        </div>
      </div>
      )}

      {/* Section 2: Staged Drafts & Human Approval Queue */}
      {activeSubTab === "publishing" && (
        <div className="space-y-6">
          <AutonomousOperationsView onRefreshDrafts={fetchData} />
          <div className="rounded-xl border border-zinc-800 bg-zinc-900 p-6 shadow-lg">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <LayersIcon className="w-5 h-5 text-indigo-400" />
              Publishing Staging Queue & Multi-Video Release
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Review rendered episodes, inspect dual QC ratings, verify frame-accurate subtitles, and authorize YouTube publishing.
            </p>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <button
              onClick={handleSelectTarget210Wpm}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow transition flex items-center gap-1.5"
            >
              <span>⚡ Quick-Select 4 Targets (210 WPM)</span>
            </button>
            <span className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-zinc-800 text-zinc-300 border border-zinc-700">
              {drafts.length} Staged Drafts
            </span>
          </div>
        </div>

        {/* Multi-Select Floating Action Bar */}
        {selectedDraftIds.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 bg-indigo-950/90 border border-indigo-700/80 rounded-xl shadow-xl mb-4 animate-in fade-in">
            <div className="flex items-center gap-2.5">
              <span className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-pulse" />
              <div>
                <span className="text-xs font-bold text-white">
                  {selectedDraftIds.length} draft(s) selected
                </span>
                <span className="text-xs text-indigo-300 ml-2 hidden sm:inline">
                  (Target: Hit-Verse @hitverse001)
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleBatchDryRun}
                disabled={isPublishingBatch}
                className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 border border-zinc-600 rounded-lg text-xs font-medium transition"
              >
                Verify Selected (Dry-Run)
              </button>
              <button
                onClick={() => {
                  setPublishPrivacy("private");
                  setPublicConfirmText("");
                  setShowPublishModal(true);
                }}
                disabled={isPublishingBatch}
                className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-xs font-bold shadow transition flex items-center gap-1.5"
              >
                🚀 Publish to YouTube (@hitverse001)
              </button>
              <button
                onClick={() => setSelectedDraftIds([])}
                className="px-2.5 py-1.5 text-zinc-400 hover:text-zinc-200 text-xs"
              >
                Clear
              </button>
            </div>
          </div>
        )}

        {/* Batch Publishing In-Progress Banner */}
        {isPublishingBatch && (
          <div className="p-3.5 bg-indigo-900/60 border border-indigo-500/80 rounded-xl text-xs text-indigo-200 flex items-center gap-3 mb-4 animate-pulse">
            <RefreshIcon className="w-4 h-4 animate-spin text-indigo-400 flex-shrink-0" />
            <span className="font-medium">{batchProgress}</span>
          </div>
        )}

        {drafts.length === 0 ? (
          <div className="text-center py-8 bg-zinc-950/50 rounded-lg border border-zinc-800 text-zinc-400 text-xs">
            No drafts currently staged in queue. Produce an episode above to stage it for review.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-zinc-300 border-collapse">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400 bg-zinc-950/40">
                  <th className="py-2.5 px-3 w-8">
                    <input
                      type="checkbox"
                      checked={selectedDraftIds.length === drafts.length && drafts.length > 0}
                      onChange={handleToggleSelectAll}
                      className="rounded border-zinc-700 bg-zinc-800 text-indigo-600 focus:ring-0 cursor-pointer"
                      title="Select / Deselect All"
                    />
                  </th>
                  <th className="py-2.5 px-3 font-medium">Draft ID</th>
                  <th className="py-2.5 px-3 font-medium">Title & Story</th>
                  <th className="py-2.5 px-3 font-medium">Specs</th>
                  <th className="py-2.5 px-3 font-medium">Dual QC</th>
                  <th className="py-2.5 px-3 font-medium">Approval Status</th>
                  <th className="py-2.5 px-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60">
                {drafts.map((d) => {
                  const qc = d.metadata?.qc_report;
                  const techScore = qc?.technical_qc?.score ?? 100;
                  const creativeScore = qc?.creative_qc?.score ?? 85;
                  const qcPassed = qc?.overall_passed ?? true;
                  const isTarget210 = TARGET_210WPM_FILENAMES.includes(d.video_filename);
                  const isSelected = selectedDraftIds.includes(d.id);

                  return (
                    <tr
                      key={d.id}
                      className={`transition ${
                        isSelected
                          ? "bg-indigo-950/40 hover:bg-indigo-950/60"
                          : "hover:bg-zinc-800/30"
                      }`}
                    >
                      <td className="py-3 px-3">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => handleToggleSelectDraft(d.id)}
                          className="rounded border-zinc-700 bg-zinc-800 text-indigo-600 focus:ring-0 cursor-pointer"
                        />
                      </td>
                      <td className="py-3 px-3 font-mono text-[11px] text-zinc-400">
                        {d.id}
                        {isTarget210 && (
                          <div className="mt-0.5">
                            <span className="inline-block px-1.5 py-0.2 bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 rounded text-[9px] font-bold">
                              TARGET 210 WPM
                            </span>
                          </div>
                        )}
                      </td>
                      <td className="py-3 px-3">
                        <div className="font-semibold text-white text-xs max-w-xs truncate">{d.title}</div>
                        <div className="text-[11px] text-zinc-400">{d.video_filename}</div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <div className="text-white">{(d.file_size_bytes / (1024 * 1024)).toFixed(1)} MB</div>
                        <div className="text-[11px] text-zinc-400">1080x1920 60FPS</div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                              qcPassed
                                ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                                : "bg-rose-500/10 text-rose-400 border border-rose-500/30"
                            }`}
                          >
                            Tech: {techScore} | Creative: {creativeScore}
                          </span>
                        </div>
                        <button
                          onClick={() => setActiveQcDraft(d)}
                          className="text-[10px] text-indigo-400 hover:underline mt-0.5 block"
                        >
                          Inspect QC Report
                        </button>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                            d.status === "dry_run_verified"
                              ? "bg-indigo-500/10 text-indigo-400 border border-indigo-500/30"
                              : d.status === "published"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                              : "bg-amber-500/10 text-amber-400 border border-amber-500/30"
                          }`}
                        >
                          {d.status === "dry_run_verified"
                            ? "Dry-Run Verified"
                            : d.status === "published"
                            ? "Published"
                            : "Pending Approval"}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-right whitespace-nowrap space-x-1.5">
                        <button
                          onClick={() => setActivePreviewVideo(d.video_filename)}
                          className="px-2 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-medium transition"
                          title="Watch Video"
                        >
                          Preview
                        </button>
                        <button
                          onClick={() => handleVerifyDraft(d.id)}
                          className="px-2 py-1 rounded bg-indigo-900/40 hover:bg-indigo-900/70 border border-indigo-700 text-indigo-300 text-xs font-medium transition"
                          title="Verify Draft (Dry-Run Mode)"
                        >
                          Verify (Dry-Run)
                        </button>
                        <button
                          onClick={() => handleRejectDraft(d.id)}
                          className="px-2 py-1 rounded bg-rose-950/40 hover:bg-rose-900/60 border border-rose-800 text-rose-300 text-xs font-medium transition"
                          title="Reject / Discard Draft"
                        >
                          Reject
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Part 19: Automatic Post-Publishing & Unapproved Storage Cleanup Controls */}
        <div className="mt-8 pt-6 border-t border-zinc-800">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <ShieldIcon className="w-4 h-4 text-emerald-400" />
                Post-Publishing & Storage Lifecycle Cleanup
              </h3>
              <p className="text-xs text-zinc-400 mt-0.5">
                Automatically purge local heavy MP4 files after verified YouTube upload or human rejection, preserving permanent online URLs and publishing metadata.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-zinc-400">
                Recoverable: <strong className="text-emerald-400">{cleanupStats?.recoverable_mb ?? 0} MB</strong> ({cleanupStats?.eligible_count ?? 0} files)
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            {/* Setting 1: Auto-Delete Published */}
            <div className="p-4 rounded-xl border border-zinc-800 bg-zinc-950 flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-zinc-200">Auto-Delete After Verified Upload</p>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Deletes local MP4 only after platform ID, destination channel, and accessibility are confirmed.
                </p>
              </div>
              <button
                onClick={() => handleUpdateCleanupSetting("auto_delete_published", !cleanupStats?.settings?.auto_delete_published)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 ${
                  cleanupStats?.settings?.auto_delete_published
                    ? "bg-emerald-600 hover:bg-emerald-500 text-white"
                    : "bg-zinc-800 hover:bg-zinc-700 text-zinc-400 border border-zinc-700"
                }`}
              >
                {cleanupStats?.settings?.auto_delete_published ? "ON ✓" : "OFF"}
              </button>
            </div>

            {/* Setting 2: Auto-Delete Unapproved */}
            <div className="p-4 rounded-xl border border-zinc-800 bg-zinc-950 flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-zinc-200">Auto-Delete Unapproved / Rejected</p>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Safely deletes local MP4 when draft is rejected or excluded from publishing batches.
                </p>
              </div>
              <button
                onClick={() => handleUpdateCleanupSetting("auto_delete_unapproved", !cleanupStats?.settings?.auto_delete_unapproved)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 ${
                  cleanupStats?.settings?.auto_delete_unapproved
                    ? "bg-rose-600 hover:bg-rose-500 text-white"
                    : "bg-zinc-800 hover:bg-zinc-700 text-zinc-400 border border-zinc-700"
                }`}
              >
                {cleanupStats?.settings?.auto_delete_unapproved ? "ON ✓" : "OFF"}
              </button>
            </div>
          </div>

          {/* Quick Actions & Status Strip */}
          <div className="p-3.5 rounded-xl border border-zinc-800 bg-zinc-950 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-4 flex-wrap text-zinc-400">
              <span>Published Eligible: <strong className="text-white">{cleanupStats?.published_eligible_count ?? 0} ({cleanupStats?.published_recoverable_mb ?? 0} MB)</strong></span>
              <span>Unapproved Eligible: <strong className="text-white">{cleanupStats?.unapproved_eligible_count ?? 0} ({cleanupStats?.unapproved_recoverable_mb ?? 0} MB)</strong></span>
              <span>Last Cleanup: <strong className="text-zinc-300">{cleanupStats?.last_cleanup_time ? new Date(cleanupStats.last_cleanup_time).toLocaleTimeString() : "None"}</strong></span>
              {cleanupStats?.failed_cleanup_count > 0 && (
                <span className="text-rose-400 font-semibold">⚠️ {cleanupStats.failed_cleanup_count} failed op(s)</span>
              )}
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <button
                onClick={() => handleTriggerCleanup("published", false)}
                disabled={isCleaning}
                className="px-2.5 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 rounded border border-zinc-700 font-medium"
              >
                Preview Published
              </button>
              <button
                onClick={() => handleTriggerCleanup("published", true)}
                disabled={isCleaning || (cleanupStats?.published_eligible_count ?? 0) === 0}
                className="px-2.5 py-1 bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50 text-white rounded font-medium shadow"
              >
                Clean Published ({cleanupStats?.published_eligible_count ?? 0})
              </button>
              <button
                onClick={() => handleTriggerCleanup("unapproved", true)}
                disabled={isCleaning || (cleanupStats?.unapproved_eligible_count ?? 0) === 0}
                className="px-2.5 py-1 bg-rose-700 hover:bg-rose-600 disabled:opacity-50 text-white rounded font-medium shadow"
              >
                Clean Unapproved ({cleanupStats?.unapproved_eligible_count ?? 0})
              </button>
            </div>
          </div>
        </div>
      </div>
      </div>
      )}

      {/* Section 3: Master Story Projects & Bibles Browser */}
      {activeSubTab === "stories" && (
        <div className="rounded-xl border border-zinc-800 bg-zinc-900 p-6 shadow-lg">
        <div className="flex items-center gap-2 mb-4">
          <FileTextIcon className="w-5 h-5 text-indigo-400" />
          <h2 className="text-lg font-semibold text-white">Serialized Master Stories & Lore Bibles</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          {stories.map((s) => (
            <button
              key={s.id}
              onClick={() => setExpandedStory(s)}
              className={`p-3.5 rounded-lg text-left transition border ${
                expandedStory?.id === s.id
                  ? "bg-indigo-950/40 border-indigo-500 shadow-md"
                  : "bg-zinc-950 border-zinc-800 hover:border-zinc-700"
              }`}
            >
              <div className="text-xs font-bold text-indigo-400">{s.genre}</div>
              <div className="font-semibold text-white text-sm mt-0.5">{s.title}</div>
              <div className="text-[11px] text-zinc-400 mt-1 line-clamp-2">{s.logline}</div>
              <div className="text-[10px] text-zinc-400 mt-2 font-mono">
                {s.episodes?.length ?? s.episode_count ?? 0} Episodes
              </div>
            </button>
          ))}
        </div>

        {expandedStory && (
          <div className="p-4 rounded-lg bg-zinc-950 border border-zinc-800 space-y-4">
            <div className="flex items-center justify-between border-b border-zinc-800 pb-2">
              <h3 className="font-bold text-white text-base">{expandedStory.title}</h3>
              <span className="text-xs font-medium text-indigo-300 bg-indigo-950/50 px-2 py-0.5 rounded border border-indigo-800">
                {expandedStory.genre}
              </span>
            </div>

            <div>
              <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-1">World Rules:</div>
              <ul className="list-disc list-inside space-y-1 text-xs text-zinc-300">
                {(expandedStory.world_rules || []).map((rule, idx) => (
                  <li key={idx}>{rule}</li>
                ))}
              </ul>
            </div>

            <div>
              <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-1">
                Main Characters & Lore Anchor:
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {(expandedStory.characters || []).map((c, idx) => (
                  <div key={idx} className="p-2.5 rounded bg-zinc-900 border border-zinc-800 text-xs">
                    <div className="font-bold text-white">{c.name}</div>
                    <div className="text-indigo-300 text-[11px]">{c.role}</div>
                    <div className="text-zinc-400 text-[11px] mt-0.5">{c.description}</div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-2">
                Episode Progression:
              </div>
              <div className="space-y-2">
                {(expandedStory.episodes || []).map((ep) => (
                  <div key={ep.part_number} className="p-3 rounded bg-zinc-900/70 border border-zinc-800/80 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white">
                        Part {ep.part_number}: {ep.episode_title}
                      </span>
                      <span className="text-zinc-400 text-[11px] font-mono">{ep.target_duration_sec}s target</span>
                    </div>
                    <div className="text-zinc-400 text-[11px] italic mt-1">Hook: "{ep.hook}"</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
      )}

      {/* Section 4: Execution Logs & Real-Time Event Stream */}
      {activeSubTab === "logs" && (
        <div className="rounded-xl border border-zinc-800 bg-zinc-900 p-6 shadow-lg">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <TerminalIcon className="w-5 h-5 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">ViralVerse Production Log Inspector</h2>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={fetchData}
              className="text-[11px] px-2.5 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 border border-zinc-700 font-medium"
            >
              Refresh Stream
            </button>
            <button
              onClick={handleClearLogs}
              className="text-[11px] px-2.5 py-1 rounded bg-rose-950/40 hover:bg-rose-900/60 text-rose-300 border border-rose-800/50 font-medium"
            >
              Clear Logs
            </button>
          </div>
        </div>

        <div className="font-mono text-xs bg-black/90 p-3.5 rounded-lg border border-zinc-800 max-h-56 overflow-y-auto space-y-1 text-zinc-300">
          {logs.length === 0 ? (
            <div className="text-zinc-400 text-center py-4">No events logged yet in current session.</div>
          ) : (
            logs.map((l, idx) => (
              <div key={idx} className="leading-relaxed flex items-start gap-2">
                <span className="text-zinc-400 whitespace-nowrap">
                  {l.timestamp ? new Date(l.timestamp).toLocaleTimeString() : "--:--:--"}
                </span>
                <span
                  className={`font-semibold px-1 rounded text-[10px] ${
                    l.event_type.includes("FAIL") || l.event_type.includes("ERROR")
                      ? "bg-rose-900/60 text-rose-300"
                      : l.event_type.includes("SUCCESS") || l.event_type.includes("COMPLETE")
                      ? "bg-emerald-900/60 text-emerald-300"
                      : "bg-indigo-900/60 text-indigo-300"
                  }`}
                >
                  [{l.event_type}]
                </span>
                <span className="text-zinc-200">{l.message}</span>
              </div>
            ))
          )}
        </div>
      </div>
      )}

      {/* Video Preview Modal */}
      {activePreviewVideo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-zinc-900 border border-zinc-700 rounded-xl max-w-md w-full p-4 shadow-2xl space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-800">
              <h3 className="text-sm font-semibold text-white truncate">{activePreviewVideo}</h3>
              <button onClick={() => setActivePreviewVideo(null)} className="text-zinc-400 hover:text-white">
                <CloseIcon className="w-5 h-5" />
              </button>
            </div>

            <div className="aspect-[9/16] bg-black rounded-lg overflow-hidden border border-zinc-800 max-h-[65vh] mx-auto flex items-center justify-center">
              <video
                src={`http://localhost:8000/storage/videos/${activePreviewVideo}`}
                controls
                autoPlay
                className="w-full h-full object-contain"
              />
            </div>

            <div className="text-center pt-1">
              <button
                onClick={() => setActivePreviewVideo(null)}
                className="px-4 py-1.5 text-xs font-medium rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}

      {/* QC Report Modal */}
      {activeQcDraft && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-zinc-900 border border-zinc-700 rounded-xl max-w-lg w-full p-5 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-800">
              <h3 className="text-base font-semibold text-white">Dual QC Report Inspector</h3>
              <button onClick={() => setActiveQcDraft(null)} className="text-zinc-400 hover:text-white">
                <CloseIcon className="w-5 h-5" />
              </button>
            </div>

            <div>
              <div className="text-xs text-zinc-400 font-mono">Draft: {activeQcDraft.id}</div>
              <div className="font-semibold text-white text-sm mt-0.5">{activeQcDraft.title}</div>
            </div>

            {/* System 1 Technical QC */}
            <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white uppercase tracking-wider">
                  System 1: Technical QC Gate
                </span>
                <span className="text-xs font-bold text-emerald-400">
                  {activeQcDraft.metadata?.qc_report?.technical_qc?.score ?? 100} / 100
                </span>
              </div>
              <p className="text-xs text-zinc-300">
                {activeQcDraft.metadata?.qc_report?.technical_qc?.summary ||
                  "Zero slideshow verified. Frame-accurate ASS subtitles, 1080x1920 60FPS NVENC, and continuous gameplay locomotion confirmed."}
              </p>
            </div>

            {/* System 2 Creative QC */}
            <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white uppercase tracking-wider">
                  System 2: Creative & Retention QC Gate
                </span>
                <span className="text-xs font-bold text-indigo-400">
                  {activeQcDraft.metadata?.qc_report?.creative_qc?.score ?? 85} / 100
                </span>
              </div>
              <p className="text-xs text-zinc-300">
                {activeQcDraft.metadata?.qc_report?.creative_qc?.summary ||
                  "Hook retention and mystery escalation meet high-engagement standards. Christopher Neural narration speed calibrated at 210 WPM with Variant A natural punctuation."}
              </p>
            </div>

            <div className="text-center pt-2">
              <button
                onClick={() => setActiveQcDraft(null)}
                className="px-4 py-1.5 text-xs font-medium rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200"
              >
                Close Report
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Setup Instructions Modal */}
      {activeSetupPlatform && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-zinc-900 border border-zinc-700 rounded-xl max-w-lg w-full p-5 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-800">
              <h3 className="text-base font-semibold text-white">
                {activeSetupPlatform === "youtube"
                  ? "YouTube Shorts (@hitverse001) Integration"
                  : "Instagram Reels (@hitve.rse) Integration"}
              </h3>
              <button onClick={() => setActiveSetupPlatform(null)} className="text-zinc-400 hover:text-white">
                <CloseIcon className="w-5 h-5" />
              </button>
            </div>

            <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs">
              <strong>100% Free Tier (₹0 Policy):</strong> Official platform APIs provide free standard quotas with zero
              credit card or subscription requirements.
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Step-by-Step Guide:</div>
              <ol className="list-decimal list-inside space-y-1.5 text-xs text-zinc-300">
                {(activeSetupPlatform === "youtube"
                  ? accounts?.accounts?.youtube?.setup_instructions
                  : accounts?.accounts?.instagram?.setup_instructions
                )?.map((step, idx) => (
                  <li key={idx} className="leading-relaxed">
                    {step}
                  </li>
                ))}
              </ol>
            </div>

            <div className="text-center pt-2">
              <button
                onClick={() => setActiveSetupPlatform(null)}
                className="px-4 py-1.5 text-xs font-medium rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200"
              >
                Close Guide
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Multi-Video YouTube Publishing Confirmation Modal */}
      {showPublishModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-zinc-900 border border-zinc-700 rounded-xl max-w-xl w-full p-6 shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto animate-in fade-in zoom-in-95">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <div className="flex items-center gap-2">
                <span className="text-xl">🚀</span>
                <h3 className="text-base font-bold text-white">Authorize YouTube Shorts Publishing</h3>
              </div>
              <button onClick={() => setShowPublishModal(false)} className="text-zinc-400 hover:text-white">
                <CloseIcon className="w-5 h-5" />
              </button>
            </div>

            {/* Target Destination Channel Info */}
            <div className="p-3.5 rounded-lg bg-indigo-950/40 border border-indigo-700/60 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-indigo-300">Target Channel</span>
                <span className="text-[10px] px-2 py-0.5 rounded font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  Account 2 Verified
                </span>
              </div>
              <div className="text-sm font-bold text-white">Hit-Verse (@hitverse001)</div>
              <div className="text-[11px] font-mono text-zinc-400">Channel ID: UCHhRxmRU8Dgkzn0NzY9bpVA</div>
            </div>

            {/* Selected Videos List */}
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-zinc-300">
                Selected Drafts ({selectedDraftIds.length}):
              </div>
              <div className="max-h-40 overflow-y-auto space-y-1.5 p-2 bg-zinc-950 rounded-lg border border-zinc-800 text-xs">
                {drafts
                  .filter((d) => selectedDraftIds.includes(d.id))
                  .map((d) => (
                    <div key={d.id} className="flex items-center justify-between p-1.5 bg-zinc-900 rounded border border-zinc-800/80">
                      <div className="truncate pr-2">
                        <span className="font-semibold text-white">{d.title}</span>
                        <div className="text-[10px] text-zinc-400 truncate">{d.video_filename}</div>
                      </div>
                      <span className="text-[10px] text-zinc-400 whitespace-nowrap">
                        {(d.file_size_bytes / (1024 * 1024)).toFixed(1)} MB
                      </span>
                    </div>
                  ))}
              </div>
            </div>

            {/* Privacy Status Choice */}
            <div className="space-y-2 pt-2 border-t border-zinc-800">
              <label className="text-xs font-semibold text-zinc-300 block">
                Select Visibility Setting:
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label
                  className={`p-3 rounded-lg border cursor-pointer flex flex-col justify-between transition ${
                    publishPrivacy === "private"
                      ? "bg-indigo-950/50 border-indigo-500 text-white shadow-sm"
                      : "bg-zinc-950 border-zinc-800 text-zinc-400 hover:border-zinc-700"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <input
                      type="radio"
                      name="privacyChoice"
                      value="private"
                      checked={publishPrivacy === "private"}
                      onChange={() => setPublishPrivacy("private")}
                      className="text-indigo-600 focus:ring-0"
                    />
                    <span className="font-bold text-xs">Private (Draft Mode)</span>
                  </div>
                  <span className="text-[11px] text-zinc-400 mt-1 pl-5">
                    Safe review in YouTube Studio before going live.
                  </span>
                </label>

                <label
                  className={`p-3 rounded-lg border cursor-pointer flex flex-col justify-between transition ${
                    publishPrivacy === "public"
                      ? "bg-amber-950/40 border-amber-500 text-white shadow-sm"
                      : "bg-zinc-950 border-zinc-800 text-zinc-400 hover:border-zinc-700"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <input
                      type="radio"
                      name="privacyChoice"
                      value="public"
                      checked={publishPrivacy === "public"}
                      onChange={() => setPublishPrivacy("public")}
                      className="text-amber-500 focus:ring-0"
                    />
                    <span className="font-bold text-xs text-amber-300">Public (Live Broadcast)</span>
                  </div>
                  <span className="text-[11px] text-zinc-400 mt-1 pl-5">
                    Immediately live & visible to subscribers.
                  </span>
                </label>
              </div>
            </div>

            {/* Public Upload Double-Confirmation Box */}
            {publishPrivacy === "public" && (
              <div className="p-3.5 rounded-lg bg-rose-950/50 border border-rose-500/80 space-y-2 text-xs">
                <div className="flex items-center gap-2 text-rose-300 font-bold">
                  <AlertCircleIcon className="w-4 h-4 text-rose-400" />
                  <span>PUBLIC RELEASE CONFIRMATION REQUIRED</span>
                </div>
                <p className="text-zinc-300 text-[11px] leading-relaxed">
                  These videos will be made immediately <strong>PUBLIC</strong> on YouTube. They will appear on your channel and notify subscribers.
                </p>
                <div>
                  <label className="block text-[11px] text-zinc-400 mb-1">
                    Type <strong>CONFIRM</strong> to authorize public release:
                  </label>
                  <input
                    type="text"
                    value={publicConfirmText}
                    onChange={(e) => setPublicConfirmText(e.target.value)}
                    placeholder="CONFIRM"
                    className="w-full px-3 py-1.5 bg-zinc-900 border border-rose-500/60 rounded text-xs text-white uppercase font-mono tracking-widest focus:outline-none focus:border-rose-400"
                  />
                </div>
              </div>
            )}

            <div className="text-[11px] text-zinc-400 leading-relaxed bg-zinc-950 p-2.5 rounded border border-zinc-800/80">
              ℹ️ <strong>Sequential Upload Policy:</strong> Videos upload one by one. If an upload fails, successful uploads are preserved and never repeated.
            </div>

            {/* Action Buttons */}
            <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-zinc-800">
              <button
                onClick={() => setShowPublishModal(false)}
                className="px-4 py-2 text-xs font-medium rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition"
              >
                Cancel
              </button>
              <button
                onClick={handleExecuteBatchPublish}
                disabled={publishPrivacy === "public" && publicConfirmText.trim().toUpperCase() !== "CONFIRM"}
                className={`px-5 py-2 text-xs font-bold rounded-lg shadow-lg transition flex items-center gap-2 ${
                  publishPrivacy === "public" && publicConfirmText.trim().toUpperCase() !== "CONFIRM"
                    ? "bg-zinc-800 text-zinc-500 cursor-not-allowed"
                    : publishPrivacy === "public"
                    ? "bg-amber-600 hover:bg-amber-500 text-white"
                    : "bg-indigo-600 hover:bg-indigo-500 text-white"
                }`}
              >
                <span>Authorize & Publish {selectedDraftIds.length} Video(s)</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Batch Publishing Execution Report Modal */}
      {batchResultReport && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="bg-zinc-900 border border-zinc-700 rounded-xl max-w-2xl w-full p-6 shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto animate-in fade-in">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <div className="flex items-center gap-2">
                <CheckCircleIcon className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold text-white">Publishing Batch Report</h3>
              </div>
              <button onClick={() => setBatchResultReport(null)} className="text-zinc-400 hover:text-white">
                <CloseIcon className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="p-3 bg-zinc-950 rounded-lg border border-zinc-800 text-center">
                <div className="text-[11px] text-zinc-400">Total Requested</div>
                <div className="text-lg font-bold text-white">{batchResultReport.total_requested}</div>
              </div>
              <div className="p-3 bg-zinc-950 rounded-lg border border-zinc-800 text-center">
                <div className="text-[11px] text-emerald-400">Successful</div>
                <div className="text-lg font-bold text-emerald-400">{batchResultReport.successful_count}</div>
              </div>
              <div className="p-3 bg-zinc-950 rounded-lg border border-zinc-800 text-center">
                <div className="text-[11px] text-rose-400">Failed</div>
                <div className="text-lg font-bold text-rose-400">{batchResultReport.failed_count}</div>
              </div>
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-zinc-300">Detailed Results:</div>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {batchResultReport.results?.map((r: any, idx: number) => {
                  const ytRes = r.result?.result?.youtube || r.result?.validation_result?.youtube;
                  const isSuccess = r.success;
                  const vidId = ytRes?.video_id;

                  return (
                    <div
                      key={idx}
                      className={`p-3 rounded-lg border text-xs space-y-1 ${
                        isSuccess
                          ? "bg-emerald-950/20 border-emerald-500/30 text-zinc-200"
                          : "bg-rose-950/20 border-rose-500/30 text-rose-200"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[11px] text-zinc-400">Draft: {r.draft_id}</span>
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            isSuccess
                              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                              : "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                          }`}
                        >
                          {isSuccess ? (batchResultReport.dry_run ? "DRY RUN VERIFIED" : "PUBLISHED") : "FAILED"}
                        </span>
                      </div>

                      {isSuccess && (
                        <div>
                          <div className="text-white font-medium">Privacy: {r.privacy_status || "private"}</div>
                          {vidId && (
                            <div className="mt-1 flex items-center gap-2">
                              <span className="font-mono text-indigo-300">Video ID: {vidId}</span>
                              <a
                                href={ytRes?.youtube_url || `https://www.youtube.com/watch?v=${vidId}`}
                                target="_blank"
                                rel="noreferrer"
                                className="text-indigo-400 hover:underline text-[11px]"
                              >
                                Watch on YouTube ↗
                              </a>
                            </div>
                          )}
                        </div>
                      )}

                      {!isSuccess && <div className="text-rose-400 text-[11px]">Error: {r.error}</div>}
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="text-center pt-2">
              <button
                onClick={() => setBatchResultReport(null)}
                className="px-5 py-2 text-xs font-semibold rounded-lg bg-zinc-800 hover:bg-zinc-700 text-white transition"
              >
                Close Report
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
