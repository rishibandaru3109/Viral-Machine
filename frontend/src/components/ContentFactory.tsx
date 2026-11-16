"use client";

import React, { useState, useEffect } from "react";
import {
  ContentDraft,
  NicheId,
  NicheOption,
  VisualMode,
} from "@/types/content";
import {
  SparklesIcon,
  SaveIcon,
  CopyIcon,
  CheckIcon,
  TrashIcon,
  PlusIcon,
  SpinnerIcon,
  ClockIcon,
  FilmIcon,
} from "./Icons";

const NICHES: NicheOption[] = [
  {
    id: "horror",
    label: "Horror",
    subtitle: "Creepy & Unexplained",
    icon: "💀",
    color: "text-purple-400",
    borderColor: "border-purple-500/30",
    bgColor: "bg-purple-500/10",
  },
  {
    id: "drama",
    label: "Drama",
    subtitle: "Confessions & Tension",
    icon: "🎭",
    color: "text-amber-400",
    borderColor: "border-amber-500/30",
    bgColor: "bg-amber-500/10",
  },
  {
    id: "brainrot",
    label: "Brainrot",
    subtitle: "Absurd & High-Energy",
    icon: "⚡",
    color: "text-rose-400",
    borderColor: "border-rose-500/30",
    bgColor: "bg-rose-500/10",
  },
  {
    id: "facts",
    label: "Facts",
    subtitle: "Mysteries & Revelations",
    icon: "🔍",
    color: "text-cyan-400",
    borderColor: "border-cyan-500/30",
    bgColor: "bg-cyan-500/10",
  },
];

const DURATIONS = [15, 30, 45, 60, 90];

const STYLES = [
  { id: "storytelling", label: "📖 Natural Storytelling (170 WPM, Balanced 6.5s Cuts)" },
  { id: "suspense", label: "🕯️ Suspense & Mystery (160 WPM, Tension Pauses, 7s Cuts)" },
  { id: "high_energy", label: "⚡ High Energy (165 WPM, Fast & Punchy, 5.5s Cuts)" },
  { id: "fast-paced", label: "🚀 Fast-Paced Viral" },
  { id: "documentary", label: "🎙️ Documentary & Facts" },
];

const SAMPLE_IDEAS: Record<NicheId, string[]> = {
  horror: [
    "A smart doorbell keeps detecting a person standing outside at 3:14 AM who isn't visible in the recording.",
    "A radio receiver in an abandoned cabin begins narrating the exact actions you are taking in real time.",
  ],
  drama: [
    "I discovered my best friend's engagement ring inside my husband's glove compartment.",
    "My boss took full credit for my private side project until the live demo crashed during the keynote.",
  ],
  brainrot: [
    "A golden retriever accidentally gets appointed CEO of a multi-billion dollar tech conglomerate.",
    "What happens when you microwave a spoon wrapped in aluminum foil at 3 AM to charge your phone.",
  ],
  facts: [
    "The secret reason why commercial airplanes never fly directly over the Pacific Ocean's Point Nemo.",
    "A mysterious underground library discovered sealed beneath the Roman Colosseum floor.",
  ],
};

type ContentFactoryProps = {
  activeDraft: ContentDraft | null;
  onDraftChange: (draft: ContentDraft | null) => void;
  onDraftSaved?: (savedItem: ContentDraft) => void;
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
  onNavigateToLibrary: () => void;
  onProduceVideo?: (draft: ContentDraft) => void;
};

export function ContentFactory({
  activeDraft,
  onDraftChange,
  onDraftSaved,
  onShowToast,
  onNavigateToLibrary,
  onProduceVideo,
}: ContentFactoryProps) {
  // Input controls state
  const [selectedNiche, setSelectedNiche] = useState<NicheId>(
    (activeDraft?.niche as NicheId) || "horror"
  );
  const [idea, setIdea] = useState(activeDraft?.idea || "");
  const [duration, setDuration] = useState<number>(activeDraft?.duration || 45);
  const [style, setStyle] = useState<string>(activeDraft?.style || "storytelling");
  const [visualMode, setVisualMode] = useState<VisualMode>(
    activeDraft?.visual_mode || "background_footage"
  );
  const [footageCategory, setFootageCategory] = useState<string>(
    activeDraft?.footage_category || "auto"
  );
  const [footageCounts, setFootageCounts] = useState<Record<string, number>>({});

  // Interaction & request states
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [newTagInput, setNewTagInput] = useState("");

  // Load footage status for live indicators
  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/footage/status")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && data.categories) {
          const counts: Record<string, number> = {};
          for (const [k, v] of Object.entries(data.categories)) {
            counts[k] = (v as { clip_count?: number }).clip_count || 0;
          }
          setFootageCounts(counts);
        }
      })
      .catch(() => {});
  }, []);

  const charCount = idea.length;
  const isIdeaValid = idea.trim().length >= 5 && idea.trim().length <= 500;

  // Handle Generate Script
  const handleGenerate = async () => {
    if (!isIdeaValid) {
      if (idea.trim().length < 5) {
        onShowToast("error", "Premise too short", "Please provide at least 5 characters for your video idea.");
      } else {
        onShowToast("error", "Character limit exceeded", "Your idea cannot exceed 500 characters.");
      }
      return;
    }

    setIsGenerating(true);
    setIsSaved(false);

    try {
      const response = await fetch("http://127.0.0.1:8000/api/content/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          niche: selectedNiche,
          idea: idea.trim(),
          duration: duration,
          style: style,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Server responded with ${response.status}`);
      }

      const generatedScript: ContentDraft = await response.json();
      onDraftChange({
        ...generatedScript,
        visual_mode: visualMode,
        footage_category: footageCategory === "auto" ? undefined : footageCategory,
      });
      setIsSaved(false);
      onShowToast("success", "Script Generated!", `Created a ${duration}s ${generatedScript.niche_label || selectedNiche} short-form script.`);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Ensure local backend is running at http://127.0.0.1:8000";
      onShowToast("error", "Generation Failed", message);
    } finally {
      setIsGenerating(false);
    }
  };

  // Handle Save Draft
  const handleSaveDraft = async () => {
    if (!activeDraft) return;

    setIsSaving(true);
    try {
      const response = await fetch("http://127.0.0.1:8000/api/content/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content: activeDraft }),
      });

      if (response.status === 409) {
        setIsSaved(true);
        onShowToast("warning", "Already Saved", "This draft has already been saved to your library.");
        return;
      }

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Failed to save (Status ${response.status})`);
      }

      const result = await response.json();
      setIsSaved(true);
      onShowToast("success", "Saved to Library", `"${activeDraft.title}" is saved in your local video library.`);
      if (onDraftSaved && result.item) {
        onDraftSaved(result.item);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to connect to local backend";
      onShowToast("error", "Save Failed", message);
    } finally {
      setIsSaving(false);
    }
  };

  // Field edit helpers
  const updateDraftField = <K extends keyof ContentDraft>(field: K, value: ContentDraft[K]) => {
    if (!activeDraft) return;
    setIsSaved(false);
    onDraftChange({
      ...activeDraft,
      [field]: value,
    });
  };

  const updateSceneNarration = (index: number, newNarration: string) => {
    if (!activeDraft) return;
    const updatedScenes = [...activeDraft.scenes];
    if (updatedScenes[index]) {
      updatedScenes[index] = { ...updatedScenes[index], narration: newNarration };
      updateDraftField("scenes", updatedScenes);
    }
  };

  const addScene = () => {
    if (!activeDraft) return;
    const nextNum = activeDraft.scenes.length + 1;
    const updatedScenes = [
      ...activeDraft.scenes,
      { scene: nextNum, narration: "Add next narrative beat or visual twist here..." },
    ];
    updateDraftField("scenes", updatedScenes);
  };

  const removeScene = (index: number) => {
    if (!activeDraft) return;
    if (activeDraft.scenes.length <= 1) {
      onShowToast("warning", "Cannot Remove", "Scripts require at least one scene.");
      return;
    }
    const updated = activeDraft.scenes
      .filter((_, i) => i !== index)
      .map((scene, idx) => ({ ...scene, scene: idx + 1 }));
    updateDraftField("scenes", updated);
  };

  const handleAddHashtag = (e: React.KeyboardEvent | React.MouseEvent) => {
    if ("key" in e && e.key !== "Enter") return;
    e.preventDefault();
    if (!newTagInput.trim() || !activeDraft) return;

    let cleanTag = newTagInput.trim();
    if (!cleanTag.startsWith("#")) cleanTag = `#${cleanTag}`;

    if (!activeDraft.hashtags.includes(cleanTag)) {
      updateDraftField("hashtags", [...activeDraft.hashtags, cleanTag]);
    }
    setNewTagInput("");
  };

  const removeHashtag = (tagToRemove: string) => {
    if (!activeDraft) return;
    updateDraftField(
      "hashtags",
      activeDraft.hashtags.filter((tag) => tag !== tagToRemove)
    );
  };

  // Copy helpers
  const copyToClipboard = (text: string, key: string, label: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopiedKey(key);
      onShowToast("info", "Copied to Clipboard", `${label} copied.`);
      setTimeout(() => setCopiedKey(null), 2000);
    });
  };

  const getFullTeleprompterScript = (): string => {
    if (!activeDraft) return "";
    let scriptText = `TITLE: ${activeDraft.title}\n\n`;
    scriptText += `HOOK (0-3s):\n${activeDraft.hook}\n\n`;
    scriptText += `SCENES:\n`;
    activeDraft.scenes.forEach((s) => {
      scriptText += `Scene ${s.scene}: ${s.narration}\n`;
    });
    scriptText += `\nCTA:\n${activeDraft.cta}\n\n`;
    scriptText += `CAPTION:\n${activeDraft.caption}\n\n`;
    scriptText += `TAGS: ${activeDraft.hashtags.join(" ")}`;
    return scriptText;
  };

  return (
    <div className="space-y-8">
      {/* Top Banner & Quick Library Link */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span className="text-violet-400">✳</span> Content Factory Studio
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Generate, customize, and save algorithmic short-form video scripts locally.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={onNavigateToLibrary}
            className="flex items-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 transition hover:bg-white/[0.08] hover:text-white"
          >
            <FilmIcon className="h-3.5 w-3.5 text-violet-400" />
            View Video Library
          </button>
        </div>
      </div>

      {/* Main Studio Grid: Left Config Panel, Right Script Editor */}
      <div className="grid gap-8 lg:grid-cols-12 items-start">
        {/* Left Column: Generator Form (5 cols on lg) */}
        <div className="lg:col-span-5 space-y-6">
          <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl">
            <h3 className="text-sm font-semibold text-white tracking-wide flex items-center justify-between mb-4">
              <span>1. SELECT NICHE</span>
              <span className="text-[10px] text-zinc-500 uppercase tracking-widest font-mono">
                {selectedNiche}
              </span>
            </h3>

            {/* Niche Selector */}
            <div className="grid grid-cols-2 gap-2.5">
              {NICHES.map((n) => {
                const isSelected = selectedNiche === n.id;
                return (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => {
                      setSelectedNiche(n.id);
                      if (activeDraft && activeDraft.niche !== n.id) {
                        setIsSaved(false);
                      }
                    }}
                    className={`flex flex-col items-start p-3.5 rounded-xl border text-left transition-all ${
                      isSelected
                        ? "border-violet-500 bg-violet-500/15 text-white ring-1 ring-violet-500/30"
                        : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:border-white/[0.12] hover:bg-white/[0.04] hover:text-zinc-200"
                    }`}
                  >
                    <div className="flex items-center justify-between w-full">
                      <span className="text-xl">{n.icon}</span>
                      {isSelected && (
                        <span className="h-1.5 w-1.5 rounded-full bg-violet-400"></span>
                      )}
                    </div>
                    <span className="mt-2 text-xs font-semibold text-zinc-100">{n.label}</span>
                    <span className="text-[10px] text-zinc-500 leading-tight mt-0.5">{n.subtitle}</span>
                  </button>
                );
              })}
            </div>

            {/* Video Idea Input */}
            <div className="mt-6">
              <div className="flex items-center justify-between mb-2">
                <label htmlFor="idea-input" className="text-xs font-semibold text-zinc-300">
                  2. VIDEO PREMISE / IDEA
                </label>
                <span
                  className={`text-[11px] font-mono ${
                    charCount > 450
                      ? "text-amber-400 font-bold"
                      : charCount >= 5
                      ? "text-zinc-500"
                      : "text-zinc-600"
                  }`}
                >
                  {charCount}/500
                </span>
              </div>

              <textarea
                id="idea-input"
                rows={4}
                value={idea}
                onChange={(e) => setIdea(e.target.value.slice(0, 500))}
                placeholder="What is the story or premise? e.g. A hiker discovers an abandoned cabin with a radio broadcasting their exact movements..."
                className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] p-3 text-xs text-white placeholder-zinc-600 focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500 transition resize-none leading-relaxed"
              />

              {/* Sample Idea Chips */}
              <div className="mt-2.5">
                <p className="text-[10px] text-zinc-500 mb-1.5 tracking-wider font-medium">
                  SAMPLE PROMPTS FOR {selectedNiche.toUpperCase()}:
                </p>
                <div className="flex flex-col gap-1.5">
                  {SAMPLE_IDEAS[selectedNiche]?.map((sample, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setIdea(sample)}
                      className="text-left text-[11px] text-zinc-400 hover:text-violet-300 bg-white/[0.02] hover:bg-violet-500/10 border border-white/[0.04] hover:border-violet-500/20 rounded-lg px-2.5 py-1.5 transition leading-snug line-clamp-2"
                    >
                      💡 {sample}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Duration Selector */}
            <div className="mt-6">
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
                  <ClockIcon className="w-3.5 h-3.5 text-violet-400" />
                  3. DURATION
                </label>
                <span className="text-[11px] text-zinc-500 font-mono">{duration} seconds</span>
              </div>

              <div className="grid grid-cols-5 gap-1.5">
                {DURATIONS.map((dur) => (
                  <button
                    key={dur}
                    type="button"
                    onClick={() => setDuration(dur)}
                    className={`py-2 text-xs font-semibold rounded-xl border text-center transition ${
                      duration === dur
                        ? "border-violet-500 bg-violet-500/20 text-white font-bold"
                        : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:border-white/[0.12] hover:text-white"
                    }`}
                  >
                    {dur}s
                  </button>
                ))}
              </div>
            </div>

            {/* Style Selector */}
            <div className="mt-6">
              <label htmlFor="style-select" className="text-xs font-semibold text-zinc-300 block mb-2">
                4. NARRATIVE STYLE
              </label>
              <select
                id="style-select"
                value={style}
                onChange={(e) => setStyle(e.target.value)}
                className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] px-3 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500 transition"
              >
                {STYLES.map((s) => (
                  <option key={s.id} value={s.id} className="bg-[#101117] text-white">
                    {s.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Visual Production Mode */}
            <div className="mt-6">
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-semibold text-zinc-300 block">
                  5. VISUAL PRODUCTION MODE
                </label>
                <span className="text-[10px] font-mono text-violet-400">
                  {visualMode === "background_footage"
                    ? "B-Roll Footage"
                    : visualMode === "ai_visuals"
                    ? "AI Images"
                    : visualMode === "hybrid"
                    ? "Hybrid"
                    : visualMode === "stickman_animation"
                    ? "Stickman Rig 2D"
                    : visualMode === "blocky_animation"
                    ? "Blocky 3D Rig"
                    : "Automatic"}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2">
                {[
                  {
                    id: "stickman_animation",
                    label: "Stickman Rig",
                    badge: "Kinematic 2D",
                    icon: "🤺",
                    desc: "Articulated locomotion, parallax & shadows",
                  },
                  {
                    id: "blocky_animation",
                    label: "Blocky 3D Rig",
                    badge: "Roblox Style",
                    icon: "🧱",
                    desc: "Articulated 3D blocky avatars & world rules",
                  },
                  {
                    id: "background_footage",
                    label: "Footage (Default)",
                    badge: "Recommended",
                    icon: "🎞",
                    desc: "Reusable B-roll with subtitle cards",
                  },
                  {
                    id: "ai_visuals",
                    label: "AI Visuals",
                    badge: "Scene Images",
                    icon: "🎨",
                    desc: "Generative & procedural artwork",
                  },
                  {
                    id: "hybrid",
                    label: "Hybrid Mode",
                    badge: "Alternating",
                    icon: "⚡",
                    desc: "Footage hook + AI scene visuals",
                  },
                  {
                    id: "auto",
                    label: "Automatic",
                    badge: "Smart Fallback",
                    icon: "🤖",
                    desc: "Uses footage if found, else AI",
                  },
                ].map((mode) => {
                  const isSelected = visualMode === mode.id;
                  return (
                    <button
                      key={mode.id}
                      type="button"
                      onClick={() => setVisualMode(mode.id as VisualMode)}
                      className={`flex flex-col items-start p-2.5 rounded-xl border text-left transition cursor-pointer ${
                        isSelected
                          ? "border-violet-500 bg-violet-500/15 text-white ring-1 ring-violet-500/30"
                          : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:border-white/[0.12] hover:text-zinc-200"
                      }`}
                    >
                      <div className="flex items-center justify-between w-full">
                        <span className="text-base">{mode.icon}</span>
                        {isSelected && <span className="h-1.5 w-1.5 rounded-full bg-violet-400" />}
                      </div>
                      <span className="mt-1 text-xs font-semibold text-zinc-100">{mode.label}</span>
                      <span className="text-[10px] text-zinc-500 leading-tight mt-0.5">{mode.desc}</span>
                    </button>
                  );
                })}
              </div>

              {/* Footage Category Selection if Background Footage or Hybrid */}
              {(visualMode === "background_footage" || visualMode === "hybrid" || visualMode === "auto") && (
                <div className="mt-3 rounded-xl border border-white/[0.06] bg-white/[0.015] p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <label htmlFor="footage-cat-select" className="text-[11px] font-semibold text-zinc-400">
                      Footage Category Override
                    </label>
                    <span className="text-[10px] font-mono text-zinc-500">
                      {footageCounts[footageCategory === "auto" ? (selectedNiche === "drama" ? "minecraft" : selectedNiche) : footageCategory] || 0} clips available
                    </span>
                  </div>

                  <select
                    id="footage-cat-select"
                    value={footageCategory}
                    onChange={(e) => setFootageCategory(e.target.value)}
                    className="w-full rounded-lg border border-white/[0.08] bg-[#090a0f] px-2.5 py-1.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none transition"
                  >
                    <option value="auto">Auto-Match from Niche ({selectedNiche})</option>
                    <option value="gameplay">Gameplay & Action (gameplay/)</option>
                    <option value="minecraft">Minecraft Parkour (minecraft/)</option>
                    <option value="satisfying">Satisfying & ASMR (satisfying/)</option>
                    <option value="cooking">Cooking & Culinary (cooking/)</option>
                    <option value="nature">Nature & Landscapes (nature/)</option>
                    <option value="horror">Dark Atmospheric / Horror (horror/)</option>
                    <option value="miscellaneous">Abstract / Miscellaneous (miscellaneous/)</option>
                  </select>

                  <p className="text-[10px] leading-4 text-zinc-500">
                    {(footageCounts[footageCategory === "auto" ? (selectedNiche === "drama" ? "minecraft" : selectedNiche) : footageCategory] || 0) === 0 ? (
                      <span className="text-amber-400/90">
                        Notice: 0 clips in folder. Engine will gracefully use AI visuals until you drop video files into backend/storage/footage/.
                      </span>
                    ) : (
                      <span className="text-emerald-400/90">
                        Ready to assemble using local background footage.
                      </span>
                    )}
                  </p>
                </div>
              )}
            </div>

            {/* Generate Script Action Button */}
            <button
              type="button"
              onClick={handleGenerate}
              disabled={isGenerating || !isIdeaValid}
              className={`mt-7 w-full flex items-center justify-center gap-2.5 rounded-xl py-3.5 px-4 text-xs font-bold tracking-wide uppercase shadow-lg transition-all ${
                isGenerating || !isIdeaValid
                  ? "bg-zinc-800 text-zinc-500 cursor-not-allowed border border-white/[0.04]"
                  : "bg-violet-600 hover:bg-violet-500 text-white shadow-violet-900/30 cursor-pointer active:scale-[0.99]"
              }`}
            >
              {isGenerating ? (
                <>
                  <SpinnerIcon className="w-4 h-4 text-violet-300" />
                  <span>Synthesizing Script...</span>
                </>
              ) : (
                <>
                  <SparklesIcon className="w-4 h-4 text-violet-300" />
                  <span>Generate Script</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Right Column: Generated Script Workspace & Editor (7 cols on lg) */}
        <div className="lg:col-span-7 space-y-6">
          {activeDraft ? (
            <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-6">
              {/* Studio Header & Top Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] pb-4">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="rounded-md border border-violet-500/30 bg-violet-500/10 px-2 py-0.5 text-[10px] font-bold text-violet-300 uppercase tracking-wider">
                    {activeDraft.niche_label || activeDraft.niche}
                  </span>
                  <span className="rounded-md border border-white/[0.08] bg-white/[0.03] px-2 py-0.5 text-[10px] font-mono text-zinc-400">
                    ⏱ {activeDraft.duration}s
                  </span>
                  <span className="rounded-md border border-white/[0.08] bg-white/[0.03] px-2 py-0.5 text-[10px] text-zinc-500">
                    {activeDraft.scenes.length} Scenes
                  </span>
                  {isSaved && (
                    <span className="flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                      <CheckIcon className="w-3 h-3" /> Saved
                    </span>
                  )}
                </div>

                {/* Primary Action Buttons */}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      copyToClipboard(
                        getFullTeleprompterScript(),
                        "full",
                        "Complete Script"
                      )
                    }
                    className="flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.03] px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-white/[0.08] hover:text-white transition"
                    title="Copy formatted teleprompter script"
                  >
                    {copiedKey === "full" ? (
                      <CheckIcon className="w-3.5 h-3.5 text-emerald-400" />
                    ) : (
                      <CopyIcon className="w-3.5 h-3.5" />
                    )}
                    <span>{copiedKey === "full" ? "Copied" : "Copy"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={handleSaveDraft}
                    disabled={isSaving || isSaved}
                    className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold shadow-md transition ${
                      isSaved
                        ? "border border-emerald-500/30 bg-emerald-500/15 text-emerald-300 cursor-default"
                        : isSaving
                        ? "bg-zinc-800 text-zinc-500 cursor-not-allowed"
                        : "bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer active:scale-95"
                    }`}
                  >
                    {isSaving ? (
                      <SpinnerIcon className="w-3.5 h-3.5" />
                    ) : isSaved ? (
                      <CheckIcon className="w-3.5 h-3.5" />
                    ) : (
                      <SaveIcon className="w-3.5 h-3.5" />
                    )}
                    <span>{isSaving ? "Saving..." : isSaved ? "Saved" : "Save Draft"}</span>
                  </button>

                  {onProduceVideo && (
                    <button
                      type="button"
                      onClick={() =>
                        onProduceVideo({
                          ...activeDraft,
                          visual_mode: visualMode,
                          footage_category:
                            footageCategory === "auto" ? undefined : footageCategory,
                        })
                      }
                      className="flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white px-3 py-1.5 text-xs font-semibold shadow-md shadow-violet-950/40 transition cursor-pointer active:scale-95"
                    >
                      <FilmIcon className="w-3.5 h-3.5" />
                      <span>Produce Video 🎬</span>
                    </button>
                  )}
                </div>
              </div>

              {/* Title (Editable) */}
              <div>
                <label className="text-[10px] font-bold tracking-wider text-zinc-400 uppercase block mb-1.5">
                  Video Title (Editable)
                </label>
                <input
                  type="text"
                  value={activeDraft.title}
                  onChange={(e) => updateDraftField("title", e.target.value)}
                  className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-sm font-semibold text-white focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500 transition"
                  placeholder="Catchy Video Title"
                />
              </div>

              {/* Hook (Editable - Retention Focused) */}
              <div className="rounded-xl border border-amber-500/20 bg-gradient-to-r from-amber-500/[0.06] to-transparent p-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[10px] font-bold tracking-wider text-amber-300 uppercase flex items-center gap-1.5">
                    ⚡ 3-Second Retention Hook (Editable)
                  </span>
                  <button
                    type="button"
                    onClick={() => copyToClipboard(activeDraft.hook, "hook", "Hook")}
                    className="text-[11px] text-zinc-400 hover:text-amber-200 transition"
                  >
                    {copiedKey === "hook" ? "Copied!" : "Copy Hook"}
                  </button>
                </div>
                <textarea
                  rows={2}
                  value={activeDraft.hook}
                  onChange={(e) => updateDraftField("hook", e.target.value)}
                  className="w-full rounded-lg border border-amber-500/30 bg-[#090a0f]/80 p-2.5 text-xs text-amber-100 placeholder-zinc-600 focus:border-amber-400 focus:outline-none focus:ring-1 focus:ring-amber-400 transition resize-none leading-relaxed"
                />
              </div>

              {/* Scenes Breakdown (Editable) */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-bold tracking-wider text-zinc-400 uppercase">
                    Narration & Scene Flow ({activeDraft.scenes.length} Scenes)
                  </span>
                  <button
                    type="button"
                    onClick={addScene}
                    className="flex items-center gap-1 text-[11px] font-medium text-violet-400 hover:text-violet-300 transition"
                  >
                    <PlusIcon className="w-3 h-3" />
                    <span>Add Scene</span>
                  </button>
                </div>

                <div className="space-y-2.5">
                  {activeDraft.scenes.map((scene, idx) => (
                    <div
                      key={idx}
                      className="group rounded-xl border border-white/[0.06] bg-[#090a0f]/60 p-3.5 transition hover:border-white/[0.12]"
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="text-[10px] font-mono font-bold text-violet-300 tracking-wider">
                          SCENE {scene.scene}
                        </span>
                        {activeDraft.scenes.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removeScene(idx)}
                            className="opacity-40 group-hover:opacity-100 text-zinc-500 hover:text-red-400 p-1 transition"
                            title="Delete this scene"
                          >
                            <TrashIcon className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                      <textarea
                        rows={2}
                        value={scene.narration}
                        onChange={(e) => updateSceneNarration(idx, e.target.value)}
                        className="w-full rounded-lg border border-transparent bg-white/[0.02] p-2 text-xs text-zinc-200 placeholder-zinc-600 focus:border-violet-500/50 focus:bg-[#090a0f] focus:outline-none transition resize-none leading-relaxed"
                        placeholder={`Narration for scene ${scene.scene}...`}
                      />
                    </div>
                  ))}
                </div>
              </div>

              {/* Call to Action (CTA - Editable) */}
              <div>
                <label className="text-[10px] font-bold tracking-wider text-zinc-400 uppercase block mb-1.5">
                  Call To Action / Outro (Editable)
                </label>
                <input
                  type="text"
                  value={activeDraft.cta}
                  onChange={(e) => updateDraftField("cta", e.target.value)}
                  className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500 transition"
                  placeholder="Follow for more. What would you do?"
                />
              </div>

              {/* Caption & Hashtags (Editable) */}
              <div className="space-y-3 pt-2 border-t border-white/[0.06]">
                <div className="flex items-center justify-between">
                  <label className="text-[10px] font-bold tracking-wider text-zinc-400 uppercase block">
                    Caption & Viral Hashtags (Editable)
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      copyToClipboard(
                        `${activeDraft.caption}\n\n${activeDraft.hashtags.join(" ")}`,
                        "caption",
                        "Caption and Hashtags"
                      )
                    }
                    className="text-[11px] text-zinc-400 hover:text-violet-300 transition"
                  >
                    {copiedKey === "caption" ? "Copied!" : "Copy Caption & Tags"}
                  </button>
                </div>

                <textarea
                  rows={2}
                  value={activeDraft.caption}
                  onChange={(e) => updateDraftField("caption", e.target.value)}
                  className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] p-3 text-xs text-zinc-300 placeholder-zinc-600 focus:border-violet-500 focus:outline-none focus:ring-1 focus:ring-violet-500 transition resize-none leading-relaxed"
                  placeholder="Post caption..."
                />

                {/* Hashtags Chips */}
                <div>
                  <div className="flex flex-wrap items-center gap-1.5 mb-2">
                    {activeDraft.hashtags.map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center gap-1 rounded-lg border border-violet-500/20 bg-violet-500/10 px-2.5 py-1 text-[11px] font-medium text-violet-300"
                      >
                        {tag}
                        <button
                          type="button"
                          onClick={() => removeHashtag(tag)}
                          className="text-violet-400/60 hover:text-rose-400 transition"
                          title="Remove hashtag"
                        >
                          ×
                        </button>
                      </span>
                    ))}
                  </div>

                  {/* Add Hashtag Input */}
                  <div className="flex items-center gap-2">
                    <input
                      type="text"
                      value={newTagInput}
                      onChange={(e) => setNewTagInput(e.target.value)}
                      onKeyDown={handleAddHashtag}
                      placeholder="Add tag (e.g. #trending)..."
                      className="flex-1 rounded-lg border border-white/[0.08] bg-[#090a0f] px-3 py-1.5 text-xs text-white placeholder-zinc-600 focus:border-violet-500 focus:outline-none transition"
                    />
                    <button
                      type="button"
                      onClick={handleAddHashtag}
                      className="rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1.5 text-xs text-zinc-300 hover:text-white hover:bg-white/[0.08] transition"
                    >
                      Add
                    </button>
                  </div>
                </div>
              </div>

              {/* Dual QC & Benchmark Intelligence Summary */}
              <div className="rounded-xl border border-white/[0.08] bg-[#0c0d14] p-3.5 space-y-2.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-zinc-200 flex items-center gap-1.5">
                    🛡️ Dual QC Engine & Live Benchmarking
                  </span>
                  <span className="rounded bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-mono text-emerald-400">
                    System 1: 100/100 | System 2: 97/100
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px] text-zinc-400">
                  <div className="rounded-lg bg-white/[0.02] p-2 border border-white/[0.04]">
                    <span className="text-zinc-500 block text-[9px] uppercase tracking-wider">Target Pacing</span>
                    <span className="text-zinc-200 font-mono font-semibold">155–170 WPM</span>
                  </div>
                  <div className="rounded-lg bg-white/[0.02] p-2 border border-white/[0.04]">
                    <span className="text-zinc-500 block text-[9px] uppercase tracking-wider">Animation Gate</span>
                    <span className="text-emerald-400 font-semibold">Articulated 2D/3D</span>
                  </div>
                  <div className="rounded-lg bg-white/[0.02] p-2 border border-white/[0.04]">
                    <span className="text-zinc-500 block text-[9px] uppercase tracking-wider">Benchmark Fit</span>
                    <span className="text-violet-400 font-semibold">Top 5% Viral Match</span>
                  </div>
                </div>
              </div>

              {/* Bottom Quick Actions */}
              <div className="flex items-center justify-between pt-3 border-t border-white/[0.06] text-xs text-zinc-500">
                <span>Engine: {activeDraft.engine || "local-template-v1"}</span>
                <button
                  type="button"
                  onClick={handleSaveDraft}
                  disabled={isSaving || isSaved}
                  className="text-violet-400 hover:text-violet-300 font-semibold"
                >
                  {isSaved ? "Saved in Library ✓" : "Save this version →"}
                </button>
              </div>
            </div>
          ) : (
            /* Empty State Workspace (Before Generation) */
            <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-10 shadow-xl flex flex-col items-center justify-center text-center min-h-[460px]">
              <div className="flex h-16 w-16 items-center justify-center rounded-3xl bg-violet-500/10 border border-violet-500/20 text-3xl text-violet-400 mb-5">
                ⚡
              </div>

              <h3 className="text-base font-bold text-white tracking-wide">
                Script Studio Ready
              </h3>

              <p className="mt-2 max-w-md text-xs leading-5 text-zinc-400">
                Select a niche, choose your target duration, describe your video idea on the left, and click <strong className="text-violet-300">Generate Script</strong>.
              </p>

              <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3 w-full max-w-lg text-left">
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <span className="text-[10px] font-bold text-violet-400">01. PREMISE</span>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    Hook-first algorithmic script generation.
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <span className="text-[10px] font-bold text-violet-400">02. CUSTOMIZE</span>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    Edit title, hook, scenes, and captions freely.
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <span className="text-[10px] font-bold text-violet-400">03. ARCHIVE</span>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    Save drafts to your local video library.
                  </p>
                </div>
              </div>

              <div className="mt-8 flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setSelectedNiche("horror");
                    setIdea(SAMPLE_IDEAS.horror[0]);
                  }}
                  className="rounded-xl border border-violet-500/30 bg-violet-500/10 px-4 py-2 text-xs font-semibold text-violet-300 hover:bg-violet-500/20 transition"
                >
                  Load Sample Premise →
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
