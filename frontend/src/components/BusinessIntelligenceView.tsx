"use client";

import React, { useState, useEffect } from "react";
import {
  ActivityIcon,
  ShieldIcon,
  ZapIcon,
  CheckCircleIcon,
  LayersIcon,
  FileTextIcon,
  ClockIcon,
  RefreshIcon,
} from "./Icons";

export function BusinessIntelligenceView({
  showToast,
}: {
  showToast?: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
}) {
  const [report, setReport] = useState<any | null>(null);
  const [calendar, setCalendar] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState<"overview" | "review" | "packaging" | "calendar">("overview");

  // Script Review State
  const [reviewTitle, setReviewTitle] = useState("The Forgotten Blueprint");
  const [reviewScript, setReviewScript] = useState(
    "Nobody was supposed to unlock the subterranean quantum archive. " +
    "For forty years, the concrete vault beneath sector nine remained sealed under military protocol. " +
    "When Dr. Cross activated the containment laser, the reflection in the glass smiled back. " +
    "Every alarm in the facility began screaming at once as the thermal grid collapsed. " +
    "Follow @hitverse001 for Part 2 to see what stepped through the mirror."
  );
  const [reviewResult, setReviewResult] = useState<any | null>(null);
  const [reviewing, setReviewing] = useState(false);

  // Packaging State
  const [pkgTitle, setPkgTitle] = useState("The Secret Vault Anomaly");
  const [pkgConcept, setPkgConcept] = useState("An ancient underground bunker holds a dangerous quantum reflection.");
  const [pkgResult, setPkgResult] = useState<any | null>(null);
  const [packaging, setPackaging] = useState(false);

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/business/report")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data) setReport(data);
      })
      .catch(() => {});

    fetch("http://127.0.0.1:8000/api/business/calendar")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.recommended_weekly_plan) setCalendar(data.recommended_weekly_plan);
      })
      .catch(() => {});
  }, []);

  const handleReviewScript = async () => {
    setReviewing(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/business/review-script", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: reviewTitle, script: reviewScript, genre: "Mystery / Sci-Fi" }),
      });
      if (res.ok) {
        const data = await res.json();
        setReviewResult(data);
        showToast?.("success", "Review Completed", `Overall Quality Score: ${data.overall_qc_score}/100 (${data.verdict})`);
      }
    } catch {
      showToast?.("error", "Error", "Script review failed.");
    } finally {
      setReviewing(false);
    }
  };

  const handleGeneratePackaging = async () => {
    setPackaging(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/business/package", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: pkgTitle,
          concept: pkgConcept,
          genre: "Mystery",
          channel_handle: "@hitverse001",
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setPkgResult(data);
        showToast?.("success", "Packaging Created", "Programmatic thumbnail & metadata rendered.");
      }
    } catch {
      showToast?.("error", "Error", "Packaging generation failed.");
    } finally {
      setPackaging(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14]">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              STRICT ₹0.00 ZERO-BUDGET LEDGER
            </span>
            <span className="text-xs text-zinc-400 font-mono">BUSINESS & STRATEGY INTELLIGENCE</span>
          </div>
          <h2 className="text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <ActivityIcon className="h-6 w-6 text-emerald-400" />
            Business Intelligence & Strategy Center
          </h2>
          <p className="text-sm text-zinc-400 max-w-2xl mt-1">
            Monitors production economics, hardware energy utilization, physical storage headroom,
            7-pass story quality evaluation, and weekly multi-format publishing schedules.
          </p>
        </div>

        {/* Tab Controls */}
        <div className="flex items-center gap-2 bg-white/[0.03] p-1 rounded-xl border border-white/[0.08]">
          <button
            onClick={() => setActiveTab("overview")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "overview" ? "bg-emerald-600 text-white shadow-md shadow-emerald-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Overview & Financials
          </button>
          <button
            onClick={() => setActiveTab("review")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "review" ? "bg-emerald-600 text-white shadow-md shadow-emerald-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            7-Pass Story Reviewer
          </button>
          <button
            onClick={() => setActiveTab("packaging")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "packaging" ? "bg-emerald-600 text-white shadow-md shadow-emerald-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Thumbnail & Packaging
          </button>
          <button
            onClick={() => setActiveTab("calendar")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "calendar" ? "bg-emerald-600 text-white shadow-md shadow-emerald-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Content Calendar
          </button>
        </div>
      </div>

      {/* TAB 1: OVERVIEW & FINANCIALS */}
      {activeTab === "overview" && report && (
        <div className="space-y-6">
          {/* Top KPI Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="p-5 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-2">
              <span className="text-[10px] font-mono text-zinc-400 font-bold uppercase">Cash Outlay</span>
              <div className="text-3xl font-black font-mono text-emerald-400">₹0.00</div>
              <p className="text-[11px] text-zinc-500 font-mono">100% Zero-Spend Policy Compliant</p>
            </div>

            <div className="p-5 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-2">
              <span className="text-[10px] font-mono text-zinc-400 font-bold uppercase">Estimated Local Power</span>
              <div className="text-3xl font-black font-mono text-sky-400">
                {report.financial?.estimated_local_power_kwh} kWh
              </div>
              <p className="text-[11px] text-zinc-500 font-mono">~₹{report.financial?.estimated_electricity_cost_inr} electricity equivalent</p>
            </div>

            <div className="p-5 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-2">
              <span className="text-[10px] font-mono text-zinc-400 font-bold uppercase">Total Media Footprint</span>
              <div className="text-3xl font-black font-mono text-white">
                {report.storage?.total_storage_mb} MB
              </div>
              <p className="text-[11px] text-zinc-500 font-mono">{report.storage?.disk_free_gb} GB disk space free</p>
            </div>

            <div className="p-5 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-2">
              <span className="text-[10px] font-mono text-zinc-400 font-bold uppercase">Success Rate</span>
              <div className="text-3xl font-black font-mono text-emerald-400">
                {report.production?.success_rate_percent}%
              </div>
              <p className="text-[11px] text-zinc-500 font-mono">{report.production?.total_videos_in_vault} vault videos verified</p>
            </div>
          </div>

          {/* Storage Economics Breakdown */}
          <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
            <h3 className="text-sm font-bold text-white font-mono tracking-wider flex items-center gap-2">
              <LayersIcon className="h-4 w-4 text-emerald-400" />
              PHYSICAL DISK BREAKDOWN (ZERO-INFLATION AUDITED)
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs font-mono">
              <div className="p-4 rounded-xl bg-black/40 border border-white/[0.06] space-y-1">
                <span className="text-zinc-400">Final Videos:</span>
                <div className="text-lg font-bold text-white">{report.storage?.breakdown?.final_videos_mb} MB</div>
              </div>
              <div className="p-4 rounded-xl bg-black/40 border border-white/[0.06] space-y-1">
                <span className="text-zinc-400">Permanent Footage:</span>
                <div className="text-lg font-bold text-sky-400">{report.storage?.breakdown?.permanent_footage_mb} MB</div>
              </div>
              <div className="p-4 rounded-xl bg-black/40 border border-white/[0.06] space-y-1">
                <span className="text-zinc-400">Audio Speech:</span>
                <div className="text-lg font-bold text-zinc-200">{report.storage?.breakdown?.audio_speech_mb} MB</div>
              </div>
              <div className="p-4 rounded-xl bg-black/40 border border-white/[0.06] space-y-1">
                <span className="text-zinc-400">Temporary Cache:</span>
                <div className="text-lg font-bold text-amber-400">{report.storage?.breakdown?.temporary_cache_mb} MB</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: 7-PASS STORY REVIEWER */}
      {activeTab === "review" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 space-y-4">
            <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
              <h3 className="text-sm font-bold text-white font-mono tracking-wider flex items-center gap-2">
                <FileTextIcon className="h-4 w-4 text-emerald-400" />
                SCRIPT TO EVALUATE
              </h3>
              <input
                type="text"
                placeholder="Story Title"
                value={reviewTitle}
                onChange={(e) => setReviewTitle(e.target.value)}
                className="w-full px-4 py-2.5 rounded-xl bg-white/[0.04] border border-white/[0.08] text-sm text-white font-semibold"
              />
              <textarea
                rows={8}
                placeholder="Paste story narration to run through all 7 quality dimensions..."
                value={reviewScript}
                onChange={(e) => setReviewScript(e.target.value)}
                className="w-full p-4 rounded-xl bg-white/[0.04] border border-white/[0.08] text-xs text-zinc-200 leading-relaxed font-mono"
              />
              <div className="flex justify-end">
                <button
                  onClick={handleReviewScript}
                  disabled={reviewing}
                  className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-bold transition shadow-lg shadow-emerald-500/20 disabled:opacity-50"
                >
                  {reviewing ? "Evaluating..." : "Run 7-Pass Quality Review"}
                </button>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            {reviewResult ? (
              <div className="p-6 rounded-2xl border border-emerald-500/30 bg-[#0d131a] space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="text-base font-bold text-white">{reviewResult.title}</h4>
                    <p className="text-xs text-zinc-400 font-mono">
                      {reviewResult.word_count} words · Est: {reviewResult.estimated_duration_sec}s
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-2xl font-black font-mono text-emerald-400">
                      {reviewResult.overall_qc_score}/100
                    </div>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300">
                      {reviewResult.verdict}
                    </span>
                  </div>
                </div>

                <div className="space-y-2 pt-2 border-t border-white/[0.06]">
                  {Object.entries(reviewResult.passes || {}).map(([key, data]: [string, any]) => (
                    <div
                      key={key}
                      className="p-3 rounded-lg bg-black/40 border border-white/[0.04] text-xs font-mono space-y-1"
                    >
                      <div className="flex justify-between items-center">
                        <span className="text-zinc-300 uppercase font-bold text-[11px]">{key.replace("_", " ")}</span>
                        <span className="text-emerald-400 font-bold">{data.score}/100</span>
                      </div>
                      <p className="text-[11px] text-zinc-400 italic">{data.notes}</p>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="p-12 text-center text-zinc-500 text-xs font-mono border border-white/[0.05] rounded-xl bg-[#0c0d14]">
                Click "Run 7-Pass Quality Review" to inspect hook retention, structure, and pacing.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: THUMBNAIL & PACKAGING */}
      {activeTab === "packaging" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 space-y-4">
            <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
              <h3 className="text-sm font-bold text-white font-mono tracking-wider">
                CONTENT PACKAGING SPECIFICATION
              </h3>
              <input
                type="text"
                placeholder="Video Title"
                value={pkgTitle}
                onChange={(e) => setPkgTitle(e.target.value)}
                className="w-full px-4 py-2.5 rounded-xl bg-white/[0.04] border border-white/[0.08] text-sm text-white font-semibold"
              />
              <textarea
                rows={3}
                placeholder="Concept summary..."
                value={pkgConcept}
                onChange={(e) => setPkgConcept(e.target.value)}
                className="w-full p-4 rounded-xl bg-white/[0.04] border border-white/[0.08] text-xs text-zinc-200 font-mono"
              />
              <div className="flex justify-end">
                <button
                  onClick={handleGeneratePackaging}
                  disabled={packaging}
                  className="px-5 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-black text-xs font-bold transition shadow-lg shadow-sky-500/20 disabled:opacity-50"
                >
                  {packaging ? "Rendering..." : "Generate Title Variants & Thumbnail"}
                </button>
              </div>
            </div>

            {pkgResult?.metadata && (
              <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
                <h4 className="text-xs font-mono font-bold text-zinc-300">TITLE A/B VARIANTS</h4>
                <div className="space-y-2">
                  {pkgResult.metadata.title_variants?.map((tv: string, idx: number) => (
                    <div
                      key={idx}
                      className="p-3 rounded-lg bg-white/[0.03] border border-white/[0.06] text-xs text-white font-medium"
                    >
                      <span className="text-sky-400 font-mono mr-2">Variant {idx === 0 ? "A" : "B"}:</span>
                      {tv}
                    </div>
                  ))}
                </div>
                <div>
                  <h4 className="text-xs font-mono font-bold text-zinc-300 mb-2">HASHTAGS</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {pkgResult.metadata.tags?.map((t: string) => (
                      <span key={t} className="px-2 py-0.5 rounded bg-sky-500/10 text-sky-400 text-[10px] font-mono">
                        {t}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-6">
            {pkgResult?.thumbnail_url ? (
              <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-3">
                <h4 className="text-xs font-mono font-bold text-zinc-300">PROGRAMMATIC 1080x1920 THUMBNAIL</h4>
                <div className="relative aspect-[9/16] w-full max-w-[280px] mx-auto rounded-xl overflow-hidden border border-white/[0.1] shadow-2xl">
                  <img
                    src={`http://127.0.0.1:8000${pkgResult.thumbnail_url}`}
                    alt="Thumbnail Preview"
                    className="w-full h-full object-cover"
                  />
                </div>
              </div>
            ) : (
              <div className="p-12 text-center text-zinc-500 text-xs font-mono border border-white/[0.05] rounded-xl bg-[#0c0d14]">
                Generate packaging to render the high-contrast vertical thumbnail.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: CONTENT CALENDAR */}
      {activeTab === "calendar" && (
        <div className="space-y-4">
          <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14]">
            <h3 className="text-sm font-bold text-white font-mono tracking-wider mb-4 flex items-center gap-2">
              <ClockIcon className="h-4 w-4 text-emerald-400" />
              RECOMMENDED 7-DAY MULTI-FORMAT SCHEDULE (HIT-VERSE)
            </h3>
            <div className="space-y-3">
              {calendar.map((item) => (
                <div
                  key={item.day_number}
                  className="p-4 rounded-xl bg-black/40 border border-white/[0.06] flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs font-mono"
                >
                  <div className="flex items-center gap-3">
                    <span className="h-7 w-7 rounded-lg bg-emerald-500/20 text-emerald-400 font-bold flex items-center justify-center shrink-0">
                      D{item.day_number}
                    </span>
                    <div>
                      <h4 className="text-sm font-bold text-white">{item.topic}</h4>
                      <p className="text-[11px] text-zinc-400">{item.slot_name} · {item.target_time_utc}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="px-2.5 py-1 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                      {item.format}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-white/[0.05] text-zinc-300">
                      {item.duration_target}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
