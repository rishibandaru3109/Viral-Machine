"use client";

import React, { useState, useEffect } from "react";
import { ContentDraft, ExportedVideo, VoiceOption } from "@/types/content";
import {
  SparklesIcon,
  CloseIcon,
  VolumeIcon,
  DownloadIcon,
  SpinnerIcon,
  FilmIcon,
  AlertCircleIcon,
} from "./Icons";

type VideoProducerProps = {
  draft: ContentDraft;
  onClose: () => void;
  onVideoExported: (video: ExportedVideo) => void;
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
};

export function VideoProducer({
  draft,
  onClose,
  onVideoExported,
  onShowToast,
}: VideoProducerProps) {
  const [voices, setVoices] = useState<VoiceOption[]>([]);
  const [selectedVoiceId, setSelectedVoiceId] = useState<string>("christopher");
  const [selectedStyle, setSelectedStyle] = useState<string>(draft.style || "storytelling");
  const [includeMusic, setIncludeMusic] = useState<boolean>(true);
  const [resolutionPreset, setResolutionPreset] = useState<string>("fast_preview");
  const [visualMode, setVisualMode] = useState<string>(draft.visual_mode || "background_footage");
  const [footageCategory, setFootageCategory] = useState<string>(draft.footage_category || "auto");

  // Preview voice state
  const [previewingAudio, setPreviewingAudio] = useState<boolean>(false);
  const [previewAudioUrl, setPreviewAudioUrl] = useState<string | null>(null);

  // Production state
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [generationStage, setGenerationStage] = useState<string>("idle");
  const [exportedVideo, setExportedVideo] = useState<ExportedVideo | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Load voices
  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/video/voices")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && Array.isArray(data.voices)) {
          setVoices(data.voices);
          // Auto-select voice matching niche
          const match = data.voices.find(
            (v: VoiceOption) => v.niche_recommendation === draft.niche.toLowerCase()
          );
          if (match) setSelectedVoiceId(match.id);
        }
      })
      .catch(() => {});
  }, [draft.niche]);

  // Voice preview
  const handlePreviewVoice = async () => {
    setPreviewingAudio(true);
    setPreviewAudioUrl(null);

    try {
      const response = await fetch("http://127.0.0.1:8000/api/video/voiceover/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          voice_id: selectedVoiceId,
          text: draft.hook || "This is a test of VIRAL MACHINE neural voiceover.",
          style: selectedStyle,
        }),
      });

      if (!response.ok) throw new Error("Voice preview failed");
      const data = await response.json();
      setPreviewAudioUrl(`http://127.0.0.1:8000${data.audio_url}`);
      onShowToast("info", "Voice Preview Ready", `Playing sample for ${selectedVoiceId}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to preview voice";
      onShowToast("error", "Preview Failed", msg);
    } finally {
      setPreviewingAudio(false);
    }
  };

  // Start Video Production
  const handleStartProduction = async () => {
    setIsGenerating(true);
    setErrorMessage(null);
    setGenerationStage("voiceover");

    try {
      const response = await fetch("http://127.0.0.1:8000/api/video/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          script: draft,
          voice_id: selectedVoiceId,
          style: selectedStyle,
          include_music: includeMusic,
          music_volume: 0.15,
          resolution_preset: resolutionPreset,
          visual_mode: visualMode,
          footage_category: footageCategory === "auto" ? null : footageCategory,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Server returned ${response.status}`);
      }

      const data = await response.json();
      const video: ExportedVideo = data.video;

      setExportedVideo(video);
      setGenerationStage("done");
      onVideoExported(video);
      onShowToast(
        "success",
        "Video Exported!",
        `"${video.title}" (${video.duration}s) ready for publishing.`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Generation failed. Verify backend is running.";
      setErrorMessage(msg);
      setGenerationStage("error");
      onShowToast("error", "Production Failed", msg);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
      <div className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-3xl border border-white/[0.1] bg-[#0c0d13] p-6 sm:p-8 shadow-2xl space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/[0.08] pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-violet-600/20 text-violet-300 border border-violet-500/30">
              <FilmIcon className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white tracking-tight">
                AI Video Production Studio
              </h3>
              <p className="text-xs text-zinc-400">
                Produce 9:16 vertical short-form video from &ldquo;{draft.title}&rdquo;
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-xl text-zinc-400 hover:text-white hover:bg-white/[0.05] transition"
          >
            <CloseIcon className="w-5 h-5" />
          </button>
        </div>

        {/* Video Player when Exported */}
        {exportedVideo ? (
          <div className="space-y-6 py-2 text-center animate-in zoom-in-95 duration-200">
            <div className="mx-auto max-w-xs overflow-hidden rounded-2xl border border-violet-500/30 bg-black shadow-2xl">
              <video
                src={`http://127.0.0.1:8000${exportedVideo.url}`}
                controls
                autoPlay
                className="w-full aspect-[9/16] object-cover"
              />
            </div>

            <div className="flex items-center justify-center gap-2 flex-wrap text-xs text-zinc-400 font-mono">
              <span className="rounded-md bg-white/[0.03] px-2.5 py-1 border border-white/[0.06]">
                ⏱ {exportedVideo.duration}s
              </span>
              <span className="rounded-md bg-white/[0.03] px-2.5 py-1 border border-white/[0.06]">
                📺 {exportedVideo.resolution}
              </span>
              <span className="rounded-md bg-white/[0.03] px-2.5 py-1 border border-white/[0.06]">
                💾 {(exportedVideo.file_size / 1024 / 1024).toFixed(2)} MB
              </span>
            </div>

            <div className="flex items-center justify-center gap-3 pt-2">
              <a
                href={`http://127.0.0.1:8000${exportedVideo.url}`}
                download={exportedVideo.filename}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-2 rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-semibold text-white shadow-lg shadow-violet-900/40 transition cursor-pointer"
              >
                <DownloadIcon className="w-4 h-4" />
                <span>Download MP4</span>
              </a>

              <button
                type="button"
                onClick={() => {
                  setExportedVideo(null);
                  setGenerationStage("idle");
                }}
                className="rounded-xl border border-white/[0.1] bg-white/[0.03] px-4 py-2.5 text-xs font-medium text-zinc-300 hover:text-white hover:bg-white/[0.08] transition"
              >
                Generate Another
              </button>
            </div>
          </div>
        ) : (
          /* Configuration Controls */
          <div className="space-y-6">
            {/* 1. Voice Selector */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-semibold text-zinc-300">
                  1. CHOOSE AI VOICE NARRATOR
                </label>
                <button
                  type="button"
                  onClick={handlePreviewVoice}
                  disabled={previewingAudio || isGenerating}
                  className="flex items-center gap-1.5 text-xs font-medium text-violet-400 hover:text-violet-300 transition disabled:opacity-50"
                >
                  {previewingAudio ? (
                    <SpinnerIcon className="w-3.5 h-3.5" />
                  ) : (
                    <VolumeIcon className="w-3.5 h-3.5" />
                  )}
                  <span>Listen Sample</span>
                </button>
              </div>

              {previewAudioUrl && (
                <div className="mb-3 rounded-xl border border-violet-500/30 bg-violet-500/10 p-2.5 flex items-center justify-between">
                  <span className="text-[11px] text-violet-300 font-mono">
                    ▶ Sample playing for {selectedVoiceId}
                  </span>
                  <audio src={previewAudioUrl} autoPlay controls className="h-7 w-48" />
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-48 overflow-y-auto pr-1">
                {voices.map((v) => {
                  const isSelected = selectedVoiceId === v.id;
                  return (
                    <button
                      key={v.id}
                      type="button"
                      onClick={() => setSelectedVoiceId(v.id)}
                      className={`flex flex-col items-start p-3 rounded-xl border text-left transition ${
                        isSelected
                          ? "border-violet-500 bg-violet-500/15 text-white ring-1 ring-violet-500/30"
                          : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:border-white/[0.12] hover:text-zinc-200"
                      }`}
                    >
                      <div className="flex items-center justify-between w-full">
                        <span className="text-xs font-bold text-white">{v.name}</span>
                        <span className="text-[10px] rounded px-1.5 py-0.5 bg-white/[0.05] text-zinc-400 font-mono">
                          {v.gender} • {v.accent}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-zinc-500 leading-snug line-clamp-1">
                        {v.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* 2. Audio & Visual Settings */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-semibold text-zinc-300 block mb-2">
                  2. PACING PROFILE & STYLE
                </label>
                <select
                  value={selectedStyle}
                  onChange={(e) => setSelectedStyle(e.target.value)}
                  className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] px-3 py-2.5 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none"
                >
                  <option value="storytelling">📖 Natural Storytelling (170 WPM, 6.5s Cuts)</option>
                  <option value="suspense">🕯️ Suspense & Mystery (160 WPM, 7.0s Cuts)</option>
                  <option value="high_energy">⚡ High Energy (165 WPM, 5.5s Cuts)</option>
                  <option value="fast-paced">🚀 Fast-Paced Viral</option>
                  <option value="documentary">🎙️ Documentary Style</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-zinc-300 block mb-2">
                  3. RENDER PRESET
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setResolutionPreset("fast_preview")}
                    className={`py-2 px-3 text-xs rounded-xl border text-center transition ${
                      resolutionPreset === "fast_preview"
                        ? "border-violet-500 bg-violet-500/20 text-white font-semibold"
                        : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:text-white"
                    }`}
                  >
                    ⚡ Fast (720p)
                  </button>
                  <button
                    type="button"
                    onClick={() => setResolutionPreset("full_hd")}
                    className={`py-2 px-3 text-xs rounded-xl border text-center transition ${
                      resolutionPreset === "full_hd"
                        ? "border-violet-500 bg-violet-500/20 text-white font-semibold"
                        : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:text-white"
                    }`}
                  >
                    💎 Full HD (1080p)
                  </button>
                </div>
              </div>
            </div>

            {/* 4. Visual Mode Selector */}
            <div>
              <label className="text-xs font-semibold text-zinc-300 block mb-2">
                4. VISUAL ENGINE / MODE
              </label>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { id: "background_footage", label: "Footage (Default)", desc: "9:16 B-roll" },
                  { id: "ai_visuals", label: "AI Visuals", desc: "Scene Images" },
                  { id: "hybrid", label: "Hybrid", desc: "Footage + AI" },
                  { id: "auto", label: "Automatic", desc: "Smart Fallback" },
                ].map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setVisualMode(m.id)}
                    className={`p-2.5 rounded-xl border text-left transition cursor-pointer ${
                      visualMode === m.id
                        ? "border-violet-500 bg-violet-500/20 text-white font-semibold"
                        : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:text-white"
                    }`}
                  >
                    <div className="text-xs">{m.label}</div>
                    <div className="text-[10px] text-zinc-500">{m.desc}</div>
                  </button>
                ))}
              </div>

              {(visualMode === "background_footage" || visualMode === "hybrid" || visualMode === "auto") && (
                <div className="mt-3">
                  <label className="text-[11px] font-semibold text-zinc-400 block mb-1">
                    Footage Category
                  </label>
                  <select
                    value={footageCategory}
                    onChange={(e) => setFootageCategory(e.target.value)}
                    className="w-full rounded-xl border border-white/[0.08] bg-[#090a0f] px-3 py-2 text-xs text-zinc-200 focus:border-violet-500 focus:outline-none"
                  >
                    <option value="auto">Auto-Match ({draft.niche})</option>
                    <option value="gameplay">Gameplay & Action (gameplay/)</option>
                    <option value="minecraft">Minecraft Parkour (minecraft/)</option>
                    <option value="satisfying">Satisfying & ASMR (satisfying/)</option>
                    <option value="cooking">Cooking & Culinary (cooking/)</option>
                    <option value="nature">Nature & Landscapes (nature/)</option>
                    <option value="horror">Dark Atmospheric / Horror (horror/)</option>
                    <option value="miscellaneous">Abstract / Miscellaneous (miscellaneous/)</option>
                  </select>
                </div>
              )}
            </div>

            {/* 5. Background Music Toggle */}
            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5">
              <div>
                <span className="text-xs font-semibold text-white block">
                  Royalty-Free Ambient Music
                </span>
                <span className="text-[11px] text-zinc-500">
                  Auto-ducks volume to 15% under voiceover narration
                </span>
              </div>
              <input
                type="checkbox"
                checked={includeMusic}
                onChange={(e) => setIncludeMusic(e.target.checked)}
                className="h-4 w-4 rounded accent-violet-600 cursor-pointer"
              />
            </div>

            {/* Error Message */}
            {errorMessage && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200 flex items-center gap-2">
                <AlertCircleIcon className="w-4 h-4 shrink-0 text-red-400" />
                <span>{errorMessage}</span>
              </div>
            )}

            {/* Generation Progress Steps (Active during generation) */}
            {isGenerating && (
              <div className="rounded-2xl border border-violet-500/30 bg-violet-500/10 p-5 space-y-3">
                <div className="flex items-center justify-between text-xs font-semibold text-violet-300">
                  <span className="flex items-center gap-2">
                    <SpinnerIcon className="w-4 h-4 text-violet-400" />
                    Generating Full Video...
                  </span>
                  <span className="font-mono text-[10px] uppercase tracking-wider text-violet-400 bg-violet-500/20 px-2 py-0.5 rounded">
                    {generationStage}
                  </span>
                </div>

                <div className="space-y-1.5 text-xs text-zinc-400">
                  <div className="flex items-center gap-2 text-violet-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-ping" />
                    <span>Stage 1: Synthesizing neural voiceover per scene</span>
                  </div>
                  <div className="flex items-center gap-2 text-violet-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-ping" />
                    <span>Stage 2: Creating matched vertical 9:16 scene visuals</span>
                  </div>
                  <div className="flex items-center gap-2 text-violet-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-ping" />
                    <span>Stage 3: Burning viral captions, mixing audio, and exporting MP4</span>
                  </div>
                </div>
              </div>
            )}

            {/* Action Button */}
            <button
              type="button"
              onClick={handleStartProduction}
              disabled={isGenerating}
              className={`w-full flex items-center justify-center gap-2.5 rounded-xl py-3.5 px-4 text-xs font-bold tracking-wide uppercase shadow-xl transition ${
                isGenerating
                  ? "bg-zinc-800 text-zinc-500 cursor-not-allowed"
                  : "bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white shadow-violet-950/40 cursor-pointer active:scale-[0.99]"
              }`}
            >
              {isGenerating ? (
                <>
                  <SpinnerIcon className="w-4 h-4" />
                  <span>Encoding Video in Engine...</span>
                </>
              ) : (
                <>
                  <SparklesIcon className="w-4 h-4 text-violet-200" />
                  <span>Produce 1080x1920 MP4 Video</span>
                </>
              )}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
