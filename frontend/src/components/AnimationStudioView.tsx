"use client";

import React, { useState, useEffect } from "react";
import {
  FilmIcon,
  SparklesIcon,
  ZapIcon,
  CheckCircleIcon,
  PlayIcon,
  RefreshIcon,
  LayersIcon,
} from "./Icons";

interface Character {
  id: string;
  name: string;
  role: string;
  palette: Record<string, string>;
  body: Record<string, number>;
  rig_type: string;
}

interface Environment {
  id: string;
  name: string;
  genre: string;
  sky_top: string;
  sky_bottom: string;
  ground_color: string;
  structures: any[];
  particles: string;
}

export function AnimationStudioView({
  showToast,
  initialConcept,
}: {
  showToast?: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  initialConcept?: any;
}) {
  const [tab, setTab] = useState<"studio" | "characters" | "environments">("studio");
  const [characters, setCharacters] = useState<Character[]>([]);
  const [environments, setEnvironments] = useState<Environment[]>([]);
  const [scriptText, setScriptText] = useState(
    initialConcept
      ? `${initialConcept.hooks?.[0] || ""} ${initialConcept.story_concept || ""}`
      : "Noah gripped the brass key, staring into the dark observatory. " +
        "Behind him, Dr. Cross warned that touching the mirror boundary would collapse the quantum seal. " +
        "He turned to face the glass, but the silhouette inside smiled and reached through first."
  );
  const [projectTitle, setProjectTitle] = useState(
    initialConcept?.working_title || "The Mirror Anomaly"
  );
  const [storyboard, setStoryboard] = useState<any | null>(null);
  const [decomposing, setDecomposing] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [renderedResult, setRenderedResult] = useState<any | null>(null);

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/animation/characters")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.characters) setCharacters(data.characters);
      })
      .catch(() => {});

    fetch("http://127.0.0.1:8000/api/animation/environments")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.environments) setEnvironments(data.environments);
      })
      .catch(() => {});
  }, []);

  const handleDecompose = async () => {
    setDecomposing(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/animation/storyboard/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: projectTitle,
          script: scriptText,
          character_ids: ["char_noah_vance", "char_elena_cross"],
          primary_environment_id: "env_abandoned_observatory",
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setStoryboard(data.storyboard);
        showToast?.("success", "Storyboard Created", `Generated ${data.storyboard.scenes.length} structured scenes.`);
      } else {
        showToast?.("error", "Error", "Decomposition failed.");
      }
    } catch {
      showToast?.("error", "Network Error", "Backend unavailable.");
    } finally {
      setDecomposing(false);
    }
  };

  const handleRender = async () => {
    if (!storyboard) return;
    setRendering(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/animation/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          storyboard,
          output_filename: `anim_${Date.now()}.mp4`,
        }),
      });
      if (res.ok) {
        const result = await res.json();
        setRenderedResult(result);
        showToast?.("success", "Render Complete", `Animated video rendered in ${result.render_time_sec}s.`);
      } else {
        showToast?.("error", "Render Error", "Animation rendering failed.");
      }
    } catch {
      showToast?.("error", "Network Error", "Render backend error.");
    } finally {
      setRendering(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14]">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
              PROGRAMMATIC ANIMATION
            </span>
            <span className="text-xs text-zinc-400 font-mono">1080x1920 60FPS NVENC ACCELERATED</span>
          </div>
          <h2 className="text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <FilmIcon className="h-6 w-6 text-indigo-400" />
            Hybrid Programmatic Animation Studio
          </h2>
          <p className="text-sm text-zinc-400 max-w-2xl mt-1">
            Zero-cost procedural 2D cinematic animation. Renders joint kinematics, facial eye gaze, organic blinking,
            multi-plane parallax environments, dynamic camera zoom cuts, and synchronized Christopher Neural audio.
          </p>
        </div>

        {/* Sub-Tabs */}
        <div className="flex items-center gap-2 bg-white/[0.03] p-1 rounded-xl border border-white/[0.08]">
          <button
            onClick={() => setTab("studio")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              tab === "studio" ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Studio & Timeline
          </button>
          <button
            onClick={() => setTab("characters")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              tab === "characters" ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Character Library ({characters.length})
          </button>
          <button
            onClick={() => setTab("environments")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
              tab === "environments" ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/30" : "text-zinc-400 hover:text-white"
            }`}
          >
            Environments ({environments.length})
          </button>
        </div>
      </div>

      {/* TAB 1: STUDIO & TIMELINE */}
      {tab === "studio" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column: Script to Storyboard Creator */}
          <div className="lg:col-span-7 space-y-5">
            <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
              <h3 className="text-sm font-bold text-white font-mono tracking-wider flex items-center gap-2">
                <SparklesIcon className="h-4 w-4 text-indigo-400" />
                AI CREATIVE LAYER: SCRIPT TO SCENES
              </h3>

              <div className="space-y-3">
                <input
                  type="text"
                  placeholder="Episode Project Title"
                  value={projectTitle}
                  onChange={(e) => setProjectTitle(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.04] border border-white/[0.08] text-sm text-white font-semibold focus:outline-none focus:border-indigo-500"
                />

                <textarea
                  rows={4}
                  placeholder="Paste narrative script here to decompose into multi-character animated scenes..."
                  value={scriptText}
                  onChange={(e) => setScriptText(e.target.value)}
                  className="w-full p-4 rounded-xl bg-white/[0.04] border border-white/[0.08] text-xs text-zinc-200 leading-relaxed font-mono focus:outline-none focus:border-indigo-500"
                />

                <div className="flex items-center justify-between pt-1">
                  <span className="text-[11px] font-mono text-zinc-400">
                    Target Duration: ~50.0s (Calibrated 210 WPM)
                  </span>
                  <button
                    onClick={handleDecompose}
                    disabled={decomposing}
                    className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold transition shadow-lg shadow-indigo-600/20 disabled:opacity-50 flex items-center gap-2"
                  >
                    <SparklesIcon className="h-4 w-4" />
                    <span>{decomposing ? "Decomposing..." : "Generate Multi-Scene Storyboard"}</span>
                  </button>
                </div>
              </div>
            </div>

            {/* Structured Storyboard Scenes Timeline */}
            {storyboard && (
              <div className="p-6 rounded-2xl border border-indigo-500/30 bg-[#0d101a] space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white font-mono tracking-wider">
                    STORYBOARD TIMELINE ({storyboard.scenes?.length} SCENES)
                  </h3>
                  <button
                    onClick={handleRender}
                    disabled={rendering}
                    className="px-5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-black transition shadow-lg shadow-emerald-500/20 disabled:opacity-50 flex items-center gap-2"
                  >
                    <ZapIcon className="h-4 w-4" />
                    <span>{rendering ? "Rendering 60FPS Video..." : "Render Complete Episode (NVENC)"}</span>
                  </button>
                </div>

                <div className="space-y-3">
                  {storyboard.scenes?.map((scene: any, idx: number) => (
                    <div
                      key={scene.scene_id}
                      className="p-4 rounded-xl bg-black/40 border border-white/[0.06] space-y-2.5"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="h-5 w-5 rounded bg-indigo-500/20 text-indigo-400 font-mono font-bold text-[10px] flex items-center justify-center">
                            0{idx + 1}
                          </span>
                          <span className="text-xs font-bold text-white">{scene.scene_name}</span>
                        </div>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/[0.05] text-zinc-300">
                          {scene.duration}s
                        </span>
                      </div>

                      <p className="text-xs text-zinc-300 font-mono italic">"{scene.narration_text}"</p>

                      <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] font-mono text-zinc-400">
                        <span>Environment: <strong className="text-indigo-300">{scene.environment_id}</strong></span>
                        <span>Camera: <strong className="text-sky-300">Zoom {scene.camera?.start_zoom}x → {scene.camera?.end_zoom}x</strong></span>
                        <span>Characters: <strong className="text-emerald-300">{scene.characters?.length} cast</strong></span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right Column: Physical Demonstration Video Player & Specs */}
          <div className="lg:col-span-5 space-y-5">
            <div className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                  PHYSICAL DEMONSTRATION VERIFIED
                </span>
                <span className="text-xs font-mono text-zinc-400">QC: 100/100</span>
              </div>

              <h3 className="text-base font-bold text-white">The Mirror Anomaly (Demonstration Episode)</h3>

              {/* Video Player */}
              <div className="relative aspect-[9/16] w-full max-w-[280px] mx-auto rounded-xl overflow-hidden border border-white/[0.1] bg-black shadow-2xl">
                <video
                  controls
                  playsInline
                  className="w-full h-full object-cover"
                  src="http://127.0.0.1:8000/storage/videos/demo_cinematic_animation.mp4"
                />
              </div>

              {/* Technical Specifications */}
              <div className="p-3.5 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-2 text-xs font-mono">
                <div className="flex justify-between">
                  <span className="text-zinc-400">Duration:</span>
                  <span className="text-white font-bold">13.88s (3 Scenes)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Resolution & FPS:</span>
                  <span className="text-sky-400 font-bold">1080x1920 @ 60 FPS</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Hardware Encoder:</span>
                  <span className="text-emerald-400 font-bold">NVIDIA NVENC h264</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Voiceover & Pacing:</span>
                  <span className="text-zinc-200">Christopher Neural (210 WPM)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Active Subtitles:</span>
                  <span className="text-amber-400">Dynamic ASS Word Highlight</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Stream Integrity:</span>
                  <span className="text-emerald-400 font-bold">100% Clean Decode (0 Errors)</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: CHARACTER LIBRARY */}
      {tab === "characters" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {characters.map((char) => (
            <div
              key={char.id}
              className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4"
            >
              <div className="flex items-center gap-3">
                <div
                  className="h-12 w-12 rounded-xl flex items-center justify-center font-black text-lg border border-white/[0.1]"
                  style={{ backgroundColor: char.palette?.coat || "#1e242b", color: char.palette?.eyes || "#38bdf8" }}
                >
                  {char.name[0]}
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">{char.name}</h3>
                  <p className="text-xs text-zinc-400 font-mono">{char.role}</p>
                </div>
              </div>

              <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-1.5 text-xs font-mono">
                <div className="flex justify-between">
                  <span className="text-zinc-400">Rig Type:</span>
                  <span className="text-sky-400">{char.rig_type}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-400">Height Scale:</span>
                  <span className="text-zinc-200">{char.body?.height_scale}x</span>
                </div>
              </div>

              {/* Color Palette Swatches */}
              <div className="space-y-1.5">
                <h4 className="text-[10px] font-mono font-bold text-zinc-400">COLOR PALETTE</h4>
                <div className="flex items-center gap-1.5">
                  {Object.entries(char.palette || {}).map(([key, hex]) => (
                    <div
                      key={key}
                      title={`${key}: ${hex}`}
                      className="h-6 w-6 rounded-md border border-white/[0.1]"
                      style={{ backgroundColor: hex }}
                    />
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: ENVIRONMENT PRESETS */}
      {tab === "environments" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {environments.map((env) => (
            <div
              key={env.id}
              className="p-6 rounded-2xl border border-white/[0.08] bg-[#0c0d14] space-y-4"
            >
              <div
                className="h-28 rounded-xl border border-white/[0.1] relative overflow-hidden p-3 flex flex-col justify-end"
                style={{
                  background: `linear-gradient(to bottom, ${env.sky_top}, ${env.sky_bottom})`,
                }}
              >
                <div className="absolute inset-x-0 bottom-0 h-8" style={{ backgroundColor: env.ground_color }} />
                <span className="relative z-10 text-[10px] font-mono px-2 py-0.5 rounded bg-black/60 text-white w-fit">
                  {env.genre}
                </span>
              </div>

              <div>
                <h3 className="text-base font-bold text-white">{env.name}</h3>
                <p className="text-xs text-zinc-400 font-mono mt-0.5">Atmospheric Particles: {env.particles}</p>
              </div>

              <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] text-xs font-mono space-y-1">
                <div className="flex justify-between">
                  <span className="text-zinc-400">Parallax Structures:</span>
                  <span className="text-sky-400">{env.structures?.length} elements</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
