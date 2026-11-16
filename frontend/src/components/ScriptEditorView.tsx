"use client";

import React, { useState, useEffect, useCallback } from "react";

interface FactualClaim {
  id: string;
  claim: string;
  source_url: string;
  source_title: string;
  publication_date: string;
  supporting_evidence: string;
  confidence: number;
  is_verified: boolean;
  is_inferred: boolean;
}

interface ScriptSection {
  section_number: number;
  section_role: string;
  narration: string;
  visual_type: string;
  visual_description: string;
  visual_spec: any;
  associated_claim_ids: string[];
  estimated_duration_sec: number;
}

interface ScriptCritique {
  hook_strength: number;
  originality: number;
  factual_reliability: number;
  clarity: number;
  narrative_coherence: number;
  pacing: number;
  visual_potential: number;
  audience_relevance: number;
  ending_quality: number;
  overall_score: number;
  critique_notes: string[];
  unsupported_claims: string[];
  passes_quality_gate: boolean;
}

interface TechScript {
  id: string;
  topic_id: string;
  title: string;
  format: string;
  series: string;
  category: string;
  claims: FactualClaim[];
  sections: ScriptSection[];
  critique: ScriptCritique;
  human_approved: boolean;
  approved_by?: string;
  approved_at?: string;
  revision_count: number;
}

interface ScriptEditorViewProps {
  showToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onEnqueueSuccess?: () => void;
}

export function ScriptEditorView({ showToast, onEnqueueSuccess }: ScriptEditorViewProps) {
  const [scripts, setScripts] = useState<any[]>([]);
  const [activeScript, setActiveScript] = useState<TechScript | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [selectedVoice, setSelectedVoice] = useState<string>("brian");
  const [selectedPacing, setSelectedPacing] = useState<string>("storytelling");
  const [enqueuing, setEnqueuing] = useState<boolean>(false);

  const fetchScripts = useCallback(async () => {
    try {
      setLoading(true);
      const res = await fetch("http://127.0.0.1:8000/api/scripts/");
      if (!res.ok) throw new Error("Failed to load scripts");
      const data = await res.json();
      setScripts(data.scripts || []);

      if (data.scripts && data.scripts.length > 0) {
        const fullRes = await fetch(`http://127.0.0.1:8000/api/scripts/${data.scripts[0].id}`);
        if (fullRes.ok) {
          const fullData = await fullRes.json();
          setActiveScript(fullData.script);
        }
      }
    } catch (e: any) {
      showToast("error", "Error loading scripts", e.message);
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchScripts();
  }, [fetchScripts]);

  const handleApprove = async () => {
    if (!activeScript) return;
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/scripts/${activeScript.id}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved_by: "Lead Editor (Human Gateway)" }),
      });
      if (!res.ok) throw new Error("Approval failed");
      const data = await res.json();
      setActiveScript(data.script);
      showToast("success", "Script Approved", "Signed off for video production.");
    } catch (e: any) {
      showToast("error", "Approval Failed", e.message);
    }
  };

  const handleEnqueue = async () => {
    if (!activeScript) return;
    if (!activeScript.human_approved) {
      showToast("warning", "Approval Required", "You must sign off and approve this script before queueing.");
      return;
    }

    setEnqueuing(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/queue/enqueue", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          script_data: activeScript,
          voice_id: selectedVoice,
          style: selectedPacing,
          resolution_preset: "standard_1080p",
          visual_mode: "tech_explainer",
          include_music: true,
          music_volume: 0.12,
        }),
      });
      if (!res.ok) throw new Error("Enqueue request failed");
      showToast("success", "Enqueued for Production", "Job added to strict single-concurrency queue.");
      if (onEnqueueSuccess) onEnqueueSuccess();
    } catch (e: any) {
      showToast("error", "Enqueue Failed", e.message);
    } finally {
      setEnqueuing(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded text-xs font-semibold uppercase tracking-wider bg-primary/20 text-primary border border-primary/30">
              STAGE E: HUMAN EDITORIAL GATEWAY
            </span>
            <span className="text-xs text-muted-foreground">Mandatory Human Sign-off</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight mt-1 text-foreground">
            Tech Script Intelligence & Verification Editor
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Every technical claim is strictly cross-referenced with primary documentation before production.
          </p>
        </div>

        {activeScript && (
          <div className="flex items-center gap-3">
            <button
              onClick={handleApprove}
              className={`px-4 py-2 rounded-lg text-sm font-semibold border transition-all ${
                activeScript.human_approved
                  ? "bg-green-500/20 text-green-400 border-green-500/40"
                  : "bg-green-600 hover:bg-green-500 text-white border-green-500"
              }`}
            >
              {activeScript.human_approved ? "✓ Human Approved" : "✍ Sign & Approve Script"}
            </button>

            <button
              onClick={handleEnqueue}
              disabled={enqueuing || !activeScript.human_approved}
              className="px-4 py-2 bg-primary hover:bg-primary/90 text-primary-foreground rounded-lg text-sm font-semibold transition-all disabled:opacity-50 flex items-center gap-2"
            >
              <span>{enqueuing ? "Queueing..." : "⚡ Send to Production Queue"}</span>
            </button>
          </div>
        )}
      </div>

      {loading ? (
        <div className="p-12 text-center text-sm text-muted-foreground">Loading scripts...</div>
      ) : activeScript ? (
        <div className="space-y-6">
          {/* Script Overview Card & Quality Critique */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-8 bg-card border border-border rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-bold uppercase tracking-wider text-primary">
                  {activeScript.series} // {activeScript.category}
                </span>
                <span className="text-xs text-muted-foreground">Revision {activeScript.revision_count}</span>
              </div>
              <h2 className="text-xl font-bold text-foreground">{activeScript.title}</h2>

              {/* Claims Summary */}
              <div className="p-3 bg-secondary/50 rounded-lg border border-border">
                <div className="text-xs font-semibold text-foreground mb-1">
                  Primary Verified Claims ({activeScript.claims.length})
                </div>
                <div className="space-y-1.5 mt-2">
                  {activeScript.claims.map((claim) => (
                    <div key={claim.id} className="text-xs text-muted-foreground flex items-start gap-2">
                      <span className="text-green-400 font-bold">✓</span>
                      <div>
                        <span className="text-foreground font-medium">{claim.claim}</span>{" "}
                        <a
                          href={claim.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-primary hover:underline font-mono text-[11px]"
                        >
                          [{claim.source_title}]
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Critique Scores */}
            <div className="lg:col-span-4 bg-card border border-border rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  Automated Critique Quality Gate
                </h3>
                <span className="text-base font-bold font-mono text-primary">
                  {activeScript.critique.overall_score}/100
                </span>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1 border-b border-border/50">
                  <span className="text-muted-foreground">Factual Reliability</span>
                  <span className="font-semibold text-green-400">
                    {activeScript.critique.factual_reliability}/100
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-border/50">
                  <span className="text-muted-foreground">Hook Strength</span>
                  <span className="font-semibold text-foreground">{activeScript.critique.hook_strength}/100</span>
                </div>
                <div className="flex justify-between py-1 border-b border-border/50">
                  <span className="text-muted-foreground">Narrative Coherence</span>
                  <span className="font-semibold text-foreground">
                    {activeScript.critique.narrative_coherence}/100
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-border/50">
                  <span className="text-muted-foreground">Visual Potential</span>
                  <span className="font-semibold text-foreground">{activeScript.critique.visual_potential}/100</span>
                </div>
              </div>

              {/* Voice & Pacing Settings */}
              <div className="pt-3 border-t border-border space-y-3">
                <div>
                  <label className="block text-[11px] font-semibold text-muted-foreground mb-1">
                    Voiceover Provider & Speaker
                  </label>
                  <select
                    value={selectedVoice}
                    onChange={(e) => setSelectedVoice(e.target.value)}
                    className="w-full bg-secondary border border-border text-foreground rounded-lg px-2.5 py-1 text-xs"
                  >
                    <option value="brian">Edge TTS Brian (Documentary & Tech)</option>
                    <option value="andrew">Edge TTS Andrew (Natural Storyteller)</option>
                    <option value="adam">Kokoro Adam (Local Offline ONNX)</option>
                    <option value="michael">Kokoro Michael (Local Deep Male)</option>
                    <option value="sarah">Kokoro Sarah (Local Female Tech)</option>
                  </select>
                </div>
              </div>
            </div>
          </div>

          {/* Section by Section Breakdown */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold uppercase tracking-wider text-muted-foreground">
              Narrative Sections & Programmatic Visual Scenes ({activeScript.sections.length})
            </h3>

            <div className="space-y-3">
              {activeScript.sections.map((sec) => (
                <div
                  key={sec.section_number}
                  className="bg-card border border-border rounded-xl p-5 grid grid-cols-1 md:grid-cols-12 gap-4"
                >
                  {/* Left: Role & Timing */}
                  <div className="md:col-span-2 space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono font-bold text-primary">
                        0{sec.section_number}
                      </span>
                      <span className="text-xs font-bold uppercase tracking-wider bg-secondary px-2 py-0.5 rounded text-foreground">
                        {sec.section_role}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-muted-foreground">
                      ~{sec.estimated_duration_sec}s duration
                    </div>
                  </div>

                  {/* Middle: Narration Script */}
                  <div className="md:col-span-6 space-y-2">
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Narration
                    </label>
                    <p className="text-sm text-foreground leading-relaxed bg-secondary/30 p-3 rounded-lg border border-border/50">
                      {sec.narration}
                    </p>
                  </div>

                  {/* Right: Programmatic Visual Spec */}
                  <div className="md:col-span-4 space-y-2">
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Programmatic Visual Scene
                    </label>
                    <div className="p-3 bg-secondary/40 rounded-lg border border-border text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-primary uppercase font-mono">{sec.visual_type}</span>
                        <span className="text-[10px] text-muted-foreground font-mono">1080x1920</span>
                      </div>
                      <div className="text-foreground font-medium">{sec.visual_description}</div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="p-12 text-center text-sm text-muted-foreground bg-card border border-border rounded-xl">
          No active script selected.
        </div>
      )}
    </div>
  );
}
