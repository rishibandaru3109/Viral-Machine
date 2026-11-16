"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  SparklesIcon,
  ZapIcon,
  PlayIcon,
  ClockIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  RefreshIcon,
  SpinnerIcon,
  TerminalIcon,
  FilmIcon,
  ShieldIcon,
  CheckIcon,
} from "./Icons";

type BulkStoryImportViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onNavigateToPublishing?: () => void;
};

interface EpisodePlan {
  part_number: number;
  total_parts: number;
  episode_title: string;
  hook: string;
  narration: string;
  cliffhanger: string;
  word_count: number;
  target_duration_sec: number;
  has_explicit_markers: boolean;
  is_incomplete_ending: boolean;
  key?: string;
}

interface StoryPlan {
  story_id: string;
  title: string;
  genre: string;
  target_audience: string;
  logline: string;
  world_rules: string[];
  characters: { name: string; role: string; description: string }[];
  master_story_full: string;
  episodes: EpisodePlan[];
  total_parts: number;
  total_words: number;
  estimated_total_duration_sec: number;
  detected_markers: string[];
  footage_category: string;
}

interface ParseResponse {
  status: string;
  stories_count: number;
  total_episodes_count: number;
  stories: StoryPlan[];
  warnings: string[];
}

interface JobEpisode {
  key: string;
  story_id: string;
  story_title: string;
  part_number: number;
  total_parts: number;
  episode_title: string;
  hook: string;
  narration: string;
  cliffhanger: string;
  footage_category: string;
  status: "pending" | "rendering" | "completed" | "failed" | "cancelled";
  video_path: string | null;
  staged_draft_id: string | null;
  qc_score: string | null;
  duration_sec: number | null;
  wpm: number | null;
  error: string | null;
  rendered_at: string | null;
}

interface BulkJob {
  job_id: string;
  created_at: string;
  status: "pending_approval" | "queued" | "running" | "paused" | "completed" | "completed_with_errors" | "failed" | "cancelled";
  total_episodes: number;
  completed_count: number;
  failed_count: number;
  current_index: number;
  current_item: string | null;
  stories_count: number;
  stories: { story_id: string; title: string; genre: string; episode_count: number }[];
  episodes: JobEpisode[];
  logs: string[];
}

export function BulkStoryImportView({ onShowToast, onNavigateToPublishing }: BulkStoryImportViewProps) {
  // Input Form State
  const [rawText, setRawText] = useState("");
  const [selectedGenre, setSelectedGenre] = useState("Storytime");
  const [selectedFootage, setSelectedFootage] = useState("minecraft");
  const [targetWpm, setTargetWpm] = useState(210);

  // Parsing & Plan State
  const [isParsing, setIsParsing] = useState(false);
  const [parsedPlan, setParsedPlan] = useState<ParseResponse | null>(null);
  const [selectedEpisodes, setSelectedEpisodes] = useState<Record<string, boolean>>({});

  // Active Job & Monitoring State
  const [activeJob, setActiveJob] = useState<BulkJob | null>(null);
  const [allJobs, setAllJobs] = useState<BulkJob[]>([]);
  const [isSubmittingApproval, setIsSubmittingApproval] = useState(false);
  const [isOperatingJob, setIsOperatingJob] = useState(false);

  const logsEndRef = useRef<HTMLDivElement>(null);

  // Fetch list of existing jobs
  const fetchJobs = useCallback(async () => {
    try {
      const res = await fetch("http://localhost:8000/api/bulk-import/jobs");
      const data = await res.json();
      if (data.status === "success" && Array.isArray(data.jobs)) {
        setAllJobs(data.jobs);
        if (data.jobs.length > 0 && !activeJob) {
          // If the most recent job is running, focus on it
          setActiveJob(data.jobs[0]);
        }
      }
    } catch {
      // silent fail on polling
    }
  }, [activeJob]);

  // Poll active job status if running
  useEffect(() => {
    fetchJobs();
    const interval = setInterval(() => {
      if (activeJob && (activeJob.status === "running" || activeJob.status === "queued")) {
        fetch(`http://localhost:8000/api/bulk-import/jobs/${activeJob.job_id}`)
          .then((r) => r.json())
          .then((data) => {
            if (data.status === "success") {
              setActiveJob(data.job);
            }
          })
          .catch(() => {});
      }
    }, 2500);
    return () => clearInterval(interval);
  }, [activeJob, fetchJobs]);

  // Scroll logs to bottom
  useEffect(() => {
    if (logsEndRef.current) {
      logsEndRef.current.scrollTop = logsEndRef.current.scrollHeight;
    }
  }, [activeJob?.logs]);

  // Sample Templates
  const handleLoadSample = (sampleType: "explicit" | "multiple" | "unmarked" | "incomplete") => {
    if (sampleType === "explicit") {
      setRawText(`[TITLE: The Midnight Frequency]
[GENRE: Cosmic Mystery / Sci-Fi]

[PART 1]
[HOOK: Every digital clock in the telemetry ward began counting backward at exactly 3:17 AM.]
Nurse Evans was finishing her thirty-six hour shift when the cardiac telemetry monitors fell into an eerie, unison beat. She rushed to room 402, but the bed was empty. On the bedside table sat an antique cassette recorder from 1984, playing her father's voice whispering coordinates to a room that was demolished twenty years ago.
[EPISODE END]

[PART 2]
[HOOK: The elevator refused to go up and plunged straight into the hospital's sealed foundation.]
She slammed her hand against the emergency open button, but the hydraulic cables hummed with impossible speed. When the brushed steel doors finally groaned open, she wasn't in the sub-basement. She was standing at the threshold of an endless concrete subway tunnel with fresh wet footprints leading into the dark.
[EPISODE END]`);
    } else if (sampleType === "multiple") {
      setRawText(`[TITLE: Story 1: The Echo in Room 14]
[GENRE: Horror / Supernatural]
[HOOK: The hotel guest in Room 14 checked out in 1992, but room service keeps receiving his orders.]
Every Tuesday at midnight, the kitchen printer spits out an order for two black coffees and a rare steak. When the night clerk walks up to the door, the latch unlocks from the inside with a slow, deliberate click.

[STORY END]

---

[TITLE: Story 2: The Red Shift Siren]
[GENRE: Urban Mystery / Thriller]
[HOOK: When the emergency siren blared at 2 PM, nobody else in the subway car heard a thing.]
Julian pulled out his earbuds, staring at the commuters scrolling on their phones like nothing was wrong. But out the window, the tunnel walls weren't gray concrete anymore—they were lined with millions of glowing red fiber-optic cables pulsing in time with his own heartbeat.`);
    } else if (sampleType === "unmarked") {
      setRawText(`I found an antique grandfather clock at an estate sale in northern Oregon that didn't have numbers on its face, only thirteen carved Roman numerals and a small brass dial that ticked backward. The seller warned me never to wind it past the eleventh chime, but I didn't believe in superstitions. I loaded it into the back of my pickup truck and drove it back to my cabin near the woods. That evening, around ten at night, the heavy pendulum began swinging on its own. A deep, hollow resonance vibrated through the floorboards of the living room. When the clock struck what should have been eleven, it didn't chime eleven times. It chimed twelve, then thirteen, and then the lights flickered out across the entire house.

In the pitch black darkness, I heard the sound of footsteps coming from inside the hollow wooden case of the clock. My heart hammered against my ribs as I grabbed my flashlight. I clicked the switch, and the yellow beam cut through the dust motes. The narrow wooden door of the grandfather clock was slowly swinging open from the inside. A pale hand reached out from the darkness, gripping the varnished edge. It wasn't human. The fingers were impossibly long and ended in black, needle-sharp claws. That was when I realized the clock wasn't measuring time. It was a countdown to a doorway that had just opened in my living room.`);
    } else if (sampleType === "incomplete") {
      setRawText(`[TITLE: The Subterranean Signal]
[GENRE: Horror / Sci-Fi]
We were descending into the abandoned Cold War silo when our Geiger counters started screaming. The lead engineer pointed his beam toward the reinforced titanium blast door. The heavy wheel had been turned from the outside, but fresh claw marks covered the metal. As we stepped through the gap, suddenly...`);
    }
    onShowToast("info", "Template Loaded", "Sample story text loaded into the editor.");
  };

  // 1. Analyze & Parse Story
  const handleParseText = async () => {
    if (!rawText.trim()) {
      onShowToast("warning", "Empty Story Text", "Please paste or write story text before analyzing.");
      return;
    }

    setIsParsing(true);
    setParsedPlan(null);

    try {
      const res = await fetch("http://localhost:8000/api/bulk-import/parse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_text: rawText,
          default_genre: selectedGenre,
          target_wpm: targetWpm,
          footage_category: selectedFootage,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Story parsing failed");
      }

      setParsedPlan(data);

      // Select all episodes by default
      const initialSelection: Record<string, boolean> = {};
      data.stories.forEach((s: StoryPlan) => {
        s.episodes.forEach((ep: EpisodePlan) => {
          const key = `${s.story_id}_p${ep.part_number}`;
          initialSelection[key] = true;
        });
      });
      setSelectedEpisodes(initialSelection);

      onShowToast(
        "success",
        "Analysis Complete",
        `Identified ${data.stories_count} story(s) and ${data.total_episodes_count} episode(s).`
      );
    } catch (err: any) {
      onShowToast("error", "Parsing Error", err.message || "Failed to analyze story text.");
    } finally {
      setIsParsing(false);
    }
  };

  // Toggle single episode selection
  const handleToggleEpisode = (key: string) => {
    setSelectedEpisodes((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  };

  // Toggle all episodes selection
  const handleToggleAll = (selectAll: boolean) => {
    if (!parsedPlan) return;
    const updated: Record<string, boolean> = {};
    parsedPlan.stories.forEach((s) => {
      s.episodes.forEach((ep) => {
        const key = `${s.story_id}_p${ep.part_number}`;
        updated[key] = selectAll;
      });
    });
    setSelectedEpisodes(updated);
  };

  // 2. Approve Plan & Start Production
  const handleApprovePlan = async (autoStart: boolean = true) => {
    if (!parsedPlan) return;

    const selectedKeys = Object.keys(selectedEpisodes).filter((k) => selectedEpisodes[k]);
    if (selectedKeys.length === 0) {
      onShowToast("warning", "No Episodes Selected", "Please select at least one episode to produce.");
      return;
    }

    setIsSubmittingApproval(true);

    try {
      const res = await fetch("http://localhost:8000/api/bulk-import/approve-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          plan: parsedPlan,
          selected_episode_keys: selectedKeys,
          auto_start: autoStart,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Failed to approve plan and start job");
      }

      setActiveJob(data.job);
      setParsedPlan(null);
      setRawText("");
      fetchJobs();

      onShowToast(
        "success",
        "Production Launched!",
        `Job ${data.job_id} initialized with ${data.job.total_episodes} episodes in sequential production.`
      );
    } catch (err: any) {
      onShowToast("error", "Launch Failed", err.message || "Failed to launch bulk production.");
    } finally {
      setIsSubmittingApproval(false);
    }
  };

  // Job Controls: Pause, Resume, Cancel, Retry
  const handleJobControl = async (action: "pause" | "resume" | "cancel" | "retry") => {
    if (!activeJob) return;
    setIsOperatingJob(true);

    try {
      const endpoint = `http://localhost:8000/api/bulk-import/jobs/${activeJob.job_id}/${action}`;
      const res = await fetch(endpoint, { method: "POST" });
      const data = await res.json();

      if (!res.ok) throw new Error(data.detail || `Action ${action} failed`);

      // Refresh job
      const ref = await fetch(`http://localhost:8000/api/bulk-import/jobs/${activeJob.job_id}`);
      const refreshed = await ref.json();
      if (refreshed.status === "success") {
        setActiveJob(refreshed.job);
      }
      fetchJobs();

      onShowToast("info", "Control Updated", `Job ${action} command executed successfully.`);
    } catch (err: any) {
      onShowToast("error", "Action Failed", err.message || `Failed to ${action} job.`);
    } finally {
      setIsOperatingJob(false);
    }
  };

  const selectedCount = Object.values(selectedEpisodes).filter(Boolean).length;
  const totalEpisodeCount = parsedPlan ? parsedPlan.total_episodes_count : 0;

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.08] pb-5">
        <div>
          <div className="flex items-center gap-2">
            <SparklesIcon className="w-5 h-5 text-emerald-400" />
            <h2 className="text-xl font-bold tracking-tight text-white">
              Bulk Story Import & Automatic Production
            </h2>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
              CORE FEATURE
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-400">
            Paste one or multiple stories with or without markers. Viral Machine independently segments episodes, synthesizes 210 WPM voiceover, burns word-level captions, generates 9:16 vertical video, and stages completed drafts.
          </p>
        </div>

        {allJobs.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={activeJob?.job_id || ""}
              onChange={(e) => {
                const found = allJobs.find((j) => j.job_id === e.target.value);
                if (found) setActiveJob(found);
              }}
              className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500 font-mono"
            >
              <option value="" disabled>Select Job History ({allJobs.length})</option>
              {allJobs.map((j) => (
                <option key={j.job_id} value={j.job_id}>
                  {j.job_id.slice(-10)} · {j.status.toUpperCase()} ({j.completed_count}/{j.total_episodes})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* SECTION 1: STORY PASTE & IMPORT EDITOR */}
      <div className="rounded-2xl border border-white/[0.08] bg-[#0e1017] p-6 space-y-4 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-bold text-white flex items-center gap-2">
            <span>Input Story Prose</span>
            <span className="text-xs text-zinc-500 font-normal">
              (Supports single stories, multiple stories, explicit markers, or raw prose)
            </span>
          </div>

          {/* Quick Sample Template Buttons */}
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="text-zinc-500 text-[11px] mr-1">Load Template:</span>
            <button
              onClick={() => handleLoadSample("explicit")}
              className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[11px] transition"
            >
              Explicit Hooks
            </button>
            <button
              onClick={() => handleLoadSample("multiple")}
              className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[11px] transition"
            >
              Multi-Story
            </button>
            <button
              onClick={() => handleLoadSample("unmarked")}
              className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[11px] transition"
            >
              Unmarked Prose
            </button>
            <button
              onClick={() => handleLoadSample("incomplete")}
              className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[11px] transition"
            >
              Incomplete Ending
            </button>
            {rawText && (
              <button
                onClick={() => setRawText("")}
                className="px-2.5 py-1 rounded-md bg-rose-950/40 hover:bg-rose-900/60 text-rose-300 text-[11px] border border-rose-800/40 transition"
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {/* Text Area */}
        <textarea
          rows={11}
          value={rawText}
          onChange={(e) => setRawText(e.target.value)}
          placeholder={`Paste your story here...\n\nExamples of supported syntax:\n• Unstructured story: Simply paste your narrative paragraphs.\n• Explicit markers: [TITLE: My Story] [GENRE: Horror] [PART 1] [HOOK: Opening line] ... [EPISODE END]\n• Multiple stories: Separate stories using --- or [STORY END]\n\nThe engine will automatically detect episode boundaries, character dialogue, and cliffhangers without cutting sentences.`}
          className="w-full px-4 py-3 bg-[#08090d] border border-white/[0.08] rounded-xl text-xs text-zinc-200 font-mono leading-relaxed focus:outline-none focus:border-emerald-500 transition resize-y"
        />

        {/* Options & Action Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
          <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-300">
            <div>
              <label className="text-[11px] text-zinc-500 block mb-1">Visual Format:</label>
              <select
                value={selectedFootage}
                onChange={(e) => setSelectedFootage(e.target.value)}
                className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 text-xs text-white focus:outline-none focus:border-emerald-500"
              >
                <option value="minecraft">Minecraft Parkour 60FPS (Default)</option>
                <option value="gta">GTA V Stunts</option>
                <option value="subway">Subway Surfers</option>
                <option value="satisfying">Satisfying Kinetic Sand</option>
              </select>
            </div>

            <div>
              <label className="text-[11px] text-zinc-500 block mb-1">Narration Target WPM:</label>
              <select
                value={targetWpm}
                onChange={(e) => setTargetWpm(Number(e.target.value))}
                className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 text-xs text-white focus:outline-none focus:border-emerald-500 font-mono"
              >
                <option value={210}>210 WPM (Calibrated High-Retention)</option>
                <option value={195}>195 WPM (Moderate Tension)</option>
                <option value={180}>180 WPM (Classic Dramatic)</option>
              </select>
            </div>

            <div>
              <label className="text-[11px] text-zinc-500 block mb-1">Fallback Genre:</label>
              <select
                value={selectedGenre}
                onChange={(e) => setSelectedGenre(e.target.value)}
                className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 text-xs text-white focus:outline-none focus:border-emerald-500"
              >
                <option value="Storytime">Auto-Detect / General Storytime</option>
                <option value="Horror / Supernatural">Horror / Supernatural</option>
                <option value="Cosmic Mystery / Sci-Fi">Cosmic Mystery / Sci-Fi</option>
                <option value="Urban Mystery / Thriller">Urban Mystery / Thriller</option>
              </select>
            </div>
          </div>

          <button
            onClick={handleParseText}
            disabled={isParsing || !rawText.trim()}
            className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 text-black font-bold text-xs shadow-lg shadow-emerald-500/20 transition flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isParsing ? <SpinnerIcon className="w-4 h-4 animate-spin text-black" /> : <SparklesIcon className="w-4 h-4 text-black" />}
            <span>{isParsing ? "Analyzing & Segmenting..." : "Analyze & Preview Segmentation"}</span>
          </button>
        </div>
      </div>

      {/* SECTION 2: PROPOSED SEGMENTATION PLAN (APPROVAL GATE) */}
      {parsedPlan && (
        <div className="rounded-2xl border border-emerald-500/30 bg-[#0e121a] p-6 space-y-5 shadow-2xl animate-in fade-in">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
            <div>
              <div className="flex items-center gap-2">
                <CheckCircleIcon className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold text-white">
                  Proposed Episode Segmentation Plan
                </h3>
              </div>
              <p className="text-xs text-zinc-400 mt-0.5">
                Review the proposed episode divisions, hook formulations, and cliffhanger CTAs. You can select specific episodes or approve all.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs text-zinc-400">
                Selected: <strong className="text-emerald-400">{selectedCount}</strong> / {totalEpisodeCount}
              </span>
              <button
                onClick={() => handleToggleAll(selectedCount !== totalEpisodeCount)}
                className="px-2.5 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs"
              >
                {selectedCount === totalEpisodeCount ? "Deselect All" : "Select All"}
              </button>
            </div>
          </div>

          {/* Warnings Banner if any */}
          {parsedPlan.warnings && parsedPlan.warnings.length > 0 && (
            <div className="p-3.5 rounded-xl bg-amber-950/40 border border-amber-500/40 text-xs text-amber-200 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <AlertCircleIcon className="w-4 h-4 text-amber-400" />
                <span>Segmentation Warnings & Enhancements:</span>
              </div>
              <ul className="list-disc list-inside space-y-0.5 text-zinc-300 text-[11px]">
                {parsedPlan.warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Stories & Episodes Cards */}
          <div className="space-y-6">
            {parsedPlan.stories.map((s, sIdx) => (
              <div key={s.story_id} className="rounded-xl border border-white/[0.07] bg-[#12151e] p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.05] pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-500/30 uppercase font-bold">
                        Story #{sIdx + 1}
                      </span>
                      <h4 className="text-sm font-bold text-white">{s.title}</h4>
                      <span className="text-xs text-zinc-400 italic">({s.genre})</span>
                    </div>
                    <div className="text-[11px] text-zinc-400 mt-1 line-clamp-1">{s.logline}</div>
                  </div>

                  <div className="text-xs text-zinc-400 font-mono">
                    {s.episodes.length} Episodes · {s.total_words} Words · Est. {s.estimated_total_duration_sec}s
                  </div>
                </div>

                {/* Episodes Grid */}
                <div className="grid grid-cols-1 gap-3">
                  {s.episodes.map((ep) => {
                    const epKey = `${s.story_id}_p${ep.part_number}`;
                    const isChecked = Boolean(selectedEpisodes[epKey]);

                    return (
                      <div
                        key={epKey}
                        onClick={() => handleToggleEpisode(epKey)}
                        className={`p-4 rounded-xl border transition cursor-pointer ${
                          isChecked
                            ? "bg-emerald-950/20 border-emerald-500/40 hover:border-emerald-400"
                            : "bg-zinc-900/40 border-zinc-800 opacity-60 hover:opacity-100"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-start gap-3">
                            <input
                              type="checkbox"
                              checked={isChecked}
                              onChange={() => handleToggleEpisode(epKey)}
                              onClick={(e) => e.stopPropagation()}
                              className="mt-1 rounded border-zinc-700 bg-zinc-800 text-emerald-500 focus:ring-0 cursor-pointer"
                            />
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="font-bold text-white text-xs">
                                  Part {ep.part_number}: {ep.episode_title}
                                </span>
                                <span className="text-[10px] font-mono text-zinc-400 px-1.5 py-0.2 rounded bg-black/40 border border-white/[0.06]">
                                  {ep.word_count} words · ~{ep.target_duration_sec}s
                                </span>
                                {ep.has_explicit_markers && (
                                  <span className="text-[9px] font-mono text-indigo-300 bg-indigo-500/20 px-1 rounded">
                                    Explicit Marker
                                  </span>
                                )}
                              </div>

                              <div className="text-[11px] text-emerald-300 font-semibold mt-1">
                                Hook: "{ep.hook}"
                              </div>

                              <p className="text-xs text-zinc-300 mt-1.5 leading-relaxed line-clamp-3">
                                {ep.narration}
                              </p>

                              <div className="text-[11px] text-zinc-400 italic mt-1.5 border-t border-white/[0.04] pt-1">
                                CTA: {ep.cliffhanger}
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          {/* Approval Launch Bar */}
          <div className="flex flex-wrap items-center justify-between gap-4 pt-4 border-t border-white/[0.08]">
            <button
              onClick={() => setParsedPlan(null)}
              className="px-4 py-2 text-xs text-zinc-400 hover:text-white transition"
            >
              Cancel / Back to Editor
            </button>

            <div className="flex items-center gap-3">
              <button
                onClick={() => handleApprovePlan(false)}
                disabled={isSubmittingApproval || selectedCount === 0}
                className="px-4 py-2 rounded-xl border border-zinc-700 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-semibold transition disabled:opacity-50"
              >
                Save as Pending Plan (Don't Start Yet)
              </button>

              <button
                onClick={() => handleApprovePlan(true)}
                disabled={isSubmittingApproval || selectedCount === 0}
                className="px-6 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-extrabold text-xs shadow-lg shadow-emerald-500/30 transition flex items-center gap-2 disabled:opacity-50"
              >
                {isSubmittingApproval ? (
                  <SpinnerIcon className="w-4 h-4 animate-spin text-black" />
                ) : (
                  <PlayIcon className="w-4 h-4 text-black fill-current" />
                )}
                <span>Approve Plan & Launch Production ({selectedCount} Episodes)</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SECTION 3: LIVE PRODUCTION MONITOR & CONTROLS */}
      {activeJob && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0e1017] p-6 space-y-6 shadow-xl">
          {/* Header & Controls */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-white/[0.08] pb-4">
            <div>
              <div className="flex items-center gap-2.5">
                <ClockIcon className="w-5 h-5 text-indigo-400" />
                <h3 className="text-base font-bold text-white">
                  Active Production Job: <span className="font-mono text-indigo-300">{activeJob.job_id}</span>
                </h3>
                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded font-bold uppercase ${
                    activeJob.status === "completed"
                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                      : activeJob.status === "running"
                      ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 animate-pulse"
                      : activeJob.status === "paused"
                      ? "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                      : "bg-zinc-800 text-zinc-300 border border-zinc-700"
                  }`}
                >
                  {activeJob.status}
                </span>
              </div>
              <p className="text-xs text-zinc-400 mt-1">
                Started {activeJob.created_at} · Total: {activeJob.total_episodes} episodes · Completed: {activeJob.completed_count} · Failed: {activeJob.failed_count}
              </p>
            </div>

            {/* Production Control Buttons */}
            <div className="flex items-center gap-2">
              {activeJob.status === "running" && (
                <button
                  onClick={() => handleJobControl("pause")}
                  disabled={isOperatingJob}
                  className="px-3.5 py-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-300 text-xs font-semibold hover:bg-amber-500/20 transition flex items-center gap-1.5"
                >
                  <span>⏸ Pause</span>
                </button>
              )}

              {activeJob.status === "paused" && (
                <button
                  onClick={() => handleJobControl("resume")}
                  disabled={isOperatingJob}
                  className="px-3.5 py-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 text-xs font-semibold hover:bg-emerald-500/20 transition flex items-center gap-1.5"
                >
                  <span>▶ Resume</span>
                </button>
              )}

              {activeJob.failed_count > 0 && activeJob.status !== "running" && (
                <button
                  onClick={() => handleJobControl("retry")}
                  disabled={isOperatingJob}
                  className="px-3.5 py-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/10 text-indigo-300 text-xs font-semibold hover:bg-indigo-500/20 transition flex items-center gap-1.5"
                >
                  <RefreshIcon className="w-3.5 h-3.5" />
                  <span>Retry {activeJob.failed_count} Failed</span>
                </button>
              )}

              {(activeJob.status === "running" || activeJob.status === "paused") && (
                <button
                  onClick={() => {
                    if (confirm("Are you sure you want to cancel remaining episodes in this job?")) {
                      handleJobControl("cancel");
                    }
                  }}
                  disabled={isOperatingJob}
                  className="px-3 py-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 text-rose-300 text-xs font-semibold hover:bg-rose-500/20 transition"
                >
                  Cancel
                </button>
              )}
            </div>
          </div>

          {/* Progress Bar & Current Status */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-zinc-300 font-mono">
              <span>
                Progress: {activeJob.completed_count} / {activeJob.total_episodes} (
                {Math.round((activeJob.completed_count / Math.max(1, activeJob.total_episodes)) * 100)}%)
              </span>
              {activeJob.current_item && (
                <span className="text-indigo-400 font-sans truncate max-w-sm">
                  Active: {activeJob.current_item}
                </span>
              )}
            </div>
            <div className="w-full bg-zinc-900 rounded-full h-2.5 overflow-hidden border border-white/[0.05]">
              <div
                className="bg-gradient-to-r from-indigo-500 to-emerald-400 h-2.5 transition-all duration-500"
                style={{
                  width: `${Math.min(100, Math.round((activeJob.completed_count / Math.max(1, activeJob.total_episodes)) * 100))}%`,
                }}
              />
            </div>
          </div>

          {/* Episodes List Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-zinc-300 border-collapse">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400 bg-zinc-950/40">
                  <th className="py-2.5 px-3 font-medium">Episode</th>
                  <th className="py-2.5 px-3 font-medium">Status</th>
                  <th className="py-2.5 px-3 font-medium">Speech & WPM</th>
                  <th className="py-2.5 px-3 font-medium">Dual QC Score</th>
                  <th className="py-2.5 px-3 font-medium">Staged Draft</th>
                  <th className="py-2.5 px-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60">
                {activeJob.episodes.map((ep) => (
                  <tr key={ep.key} className="hover:bg-zinc-800/20 transition">
                    <td className="py-3 px-3">
                      <div className="font-semibold text-white">{ep.story_title}</div>
                      <div className="text-zinc-400 text-[11px]">{ep.episode_title}</div>
                    </td>
                    <td className="py-3 px-3">
                      {ep.status === "completed" && (
                        <span className="inline-flex items-center gap-1 text-emerald-400 font-bold text-[11px]">
                          <CheckCircleIcon className="w-3.5 h-3.5" /> Completed
                        </span>
                      )}
                      {ep.status === "rendering" && (
                        <span className="inline-flex items-center gap-1 text-indigo-400 font-bold text-[11px] animate-pulse">
                          <SpinnerIcon className="w-3.5 h-3.5 animate-spin" /> Rendering...
                        </span>
                      )}
                      {ep.status === "pending" && (
                        <span className="text-zinc-500 text-[11px]">Pending</span>
                      )}
                      {ep.status === "failed" && (
                        <span className="inline-flex items-center gap-1 text-rose-400 font-bold text-[11px]" title={ep.error || ""}>
                          <AlertCircleIcon className="w-3.5 h-3.5" /> Failed
                        </span>
                      )}
                      {ep.status === "cancelled" && (
                        <span className="text-zinc-500 text-[11px]">Cancelled</span>
                      )}
                    </td>
                    <td className="py-3 px-3 font-mono text-[11px] text-zinc-300">
                      {ep.duration_sec ? `${Math.round(ep.duration_sec)}s (${ep.wpm || 210} WPM)` : "—"}
                    </td>
                    <td className="py-3 px-3">
                      {ep.qc_score ? (
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
                          {ep.qc_score}
                        </span>
                      ) : (
                        <span className="text-zinc-600">—</span>
                      )}
                    </td>
                    <td className="py-3 px-3 font-mono text-[11px]">
                      {ep.staged_draft_id ? (
                        <span className="text-indigo-400 font-bold flex items-center gap-1">
                          <ShieldIcon className="w-3 h-3 text-indigo-400" />
                          {ep.staged_draft_id}
                        </span>
                      ) : (
                        <span className="text-zinc-600">—</span>
                      )}
                    </td>
                    <td className="py-3 px-3 text-right">
                      {ep.video_path && (
                        <button
                          onClick={() => {
                            if (onNavigateToPublishing) onNavigateToPublishing();
                          }}
                          className="text-xs text-sky-400 hover:underline font-semibold"
                        >
                          View in Staging →
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Live Execution Event Stream */}
          <div className="rounded-xl border border-white/[0.06] bg-black/50 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-zinc-300">
              <TerminalIcon className="w-3.5 h-3.5 text-indigo-400" />
              <span>Bulk Production Event Stream</span>
            </div>
            <div
              ref={logsEndRef}
              className="h-32 overflow-y-auto space-y-1 font-mono text-[11px] text-zinc-400 leading-relaxed"
            >
              {activeJob.logs && activeJob.logs.map((log, idx) => (
                <div key={idx} className="whitespace-pre-wrap">{log}</div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
