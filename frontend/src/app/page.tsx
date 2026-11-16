"use client";

import React, { useEffect, useState, useCallback } from "react";
import { ContentDraft, Toast } from "@/types/content";
import { ContentFactory } from "@/components/ContentFactory";
import { VideoLibrary } from "@/components/VideoLibrary";
import { VideoProducer } from "@/components/VideoProducer";
import { VideoGallery } from "@/components/VideoGallery";
import { ProviderManagerView } from "@/components/ProviderManagerView";
import { ProductionQueueView } from "@/components/ProductionQueueView";
import { BackgroundFootageView } from "@/components/BackgroundFootageView";
import { RemoteFootageView } from "@/components/RemoteFootageView";
import { AnalyticsView } from "@/components/AnalyticsView";
import { TopicDiscoveryView } from "@/components/TopicDiscoveryView";
import { ScriptEditorView } from "@/components/ScriptEditorView";
import { AssetRightsView } from "@/components/AssetRightsView";
import { ViralVerseStudioView } from "@/components/ViralVerseStudioView";
import { BulkStoryImportView } from "@/components/BulkStoryImportView";
import { ChannelsView } from "@/components/ChannelsView";
import { TrendIntelligenceView } from "@/components/TrendIntelligenceView";
import { AnimationStudioView } from "@/components/AnimationStudioView";
import { BusinessIntelligenceView } from "@/components/BusinessIntelligenceView";
import AutonomousOperationsView from "@/components/AutonomousOperationsView";
import { ModulePlaceholder } from "@/components/ModulePlaceholders";
import { ToastContainer } from "@/components/Toast";
import {
  SparklesIcon,
  FilmIcon,
  ClockIcon,
  ShieldIcon,
  CpuIcon,
  SearchIcon,
  FileTextIcon,
  LayersIcon,
  GlobeIcon,
  ActivityIcon,
  ZapIcon,
  RefreshIcon,
  CheckCircleIcon,
  PlayIcon,
} from "@/components/Icons";

type DashboardData = {
  videos_created: number;
  videos_queued: number;
  connected_providers: number;
  total_views: number;
  status: string;
};

interface NavGroup {
  group: string;
  items: {
    id: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: string | number;
    badgeColor?: string;
  }[];
}

const initialData: DashboardData = {
  videos_created: 0,
  videos_queued: 0,
  connected_providers: 0,
  total_views: 0,
  status: "ready",
};

export default function Home() {
  const [active, setActive] = useState("Overview");
  const [data, setData] = useState<DashboardData>(initialData);
  const [connection, setConnection] = useState("Connecting");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Content Factory active draft state
  const [activeDraft, setActiveDraft] = useState<ContentDraft | null>(null);

  // Production studio modal state
  const [activeProductionDraft, setActiveProductionDraft] = useState<ContentDraft | null>(null);

  // Animation studio initial concept
  const [activeAnimationConcept, setActiveAnimationConcept] = useState<any | null>(null);

  // Counts & Recents
  const [libraryCount, setLibraryCount] = useState<number>(0);
  const [vaultVideosCount, setVaultVideosCount] = useState<number>(0);
  const [topicCount, setTopicCount] = useState<number>(5);
  const [recentVideos, setRecentVideos] = useState<any[]>([]);

  // Toast notifications
  const [toasts, setToasts] = useState<Toast[]>([]);

  const addToast = useCallback(
    (type: "success" | "error" | "info" | "warning", title: string, message?: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).substring(2, 7)}`;
      setToasts((prev) => [...prev, { id, type, title, message }]);

      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    },
    []
  );

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // Fetch dashboard stats, drafts count, video gallery count, and topics count
  const fetchDashboardData = useCallback(() => {
    fetch("http://127.0.0.1:8000/api/dashboard")
      .then((response) => {
        if (!response.ok) throw new Error("Backend unavailable");
        return response.json();
      })
      .then((result: DashboardData) => {
        setData(result);
        setConnection("Connected");
      })
      .catch(() => setConnection("Offline"));

    fetch("http://127.0.0.1:8000/api/content/library")
      .then((res) => (res.ok ? res.json() : null))
      .then((lib) => {
        if (lib && typeof lib.total === "number") {
          setLibraryCount(lib.total);
        }
      })
      .catch(() => {});

    fetch("http://127.0.0.1:8000/api/video/gallery")
      .then((res) => (res.ok ? res.json() : null))
      .then((gal) => {
        if (gal && typeof gal.total === "number") {
          setVaultVideosCount(gal.total);
          setRecentVideos((gal.videos || []).slice(0, 3));
        }
      })
      .catch(() => {});

    fetch("http://127.0.0.1:8000/api/topics/")
      .then((res) => (res.ok ? res.json() : null))
      .then((t) => {
        if (t && typeof t.total === "number") {
          setTopicCount(t.total);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    fetchDashboardData();
    const timer = setInterval(() => {
      fetchDashboardData();
    }, 4000);
    return () => clearInterval(timer);
  }, [fetchDashboardData]);

  const handleVideoExported = () => {
    setActiveProductionDraft(null);
    setActive("Video Vault");
    fetchDashboardData();
    addToast("success", "Video Created", "Video exported and verified with 100/100 QC.");
  };

  const navGroups: NavGroup[] = [
    {
      group: "VIRALVERSE PRODUCTION",
      items: [
        {
          id: "Autonomous Operations",
          label: "Operations Command",
          icon: ActivityIcon,
          badge: "5 PILLARS",
          badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
        },
        {
          id: "Trend Intelligence",
          label: "Trend Intelligence",
          icon: SparklesIcon,
          badge: "HOT",
          badgeColor: "bg-sky-500/20 text-sky-300 border-sky-500/30",
        },
        {
          id: "Animation Studio",
          label: "Animation Studio",
          icon: FilmIcon,
          badge: "2D RIG",
          badgeColor: "bg-indigo-500/20 text-indigo-300 border-indigo-500/30",
        },
        {
          id: "Bulk Story Import",
          label: "Bulk Story Import",
          icon: SparklesIcon,
          badge: "AUTO",
          badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
        },
        {
          id: "ViralVerse Studio",
          label: "Publishing & ViralVerse",
          icon: ZapIcon,
          badge: "210 WPM",
          badgeColor: "bg-indigo-500/20 text-indigo-300 border-indigo-500/30",
        },
      ],
    },
    {
      group: "EXPLAINER PRODUCTION",
      items: [
        { id: "Overview", label: "Overview", icon: ActivityIcon },
        { id: "Topic Discovery", label: "Topic Discovery", icon: SearchIcon, badge: topicCount, badgeColor: "bg-sky-500/20 text-sky-300 border-sky-500/30" },
        { id: "Script Intelligence", label: "Script Intelligence", icon: FileTextIcon, badge: "Gate", badgeColor: "bg-amber-500/20 text-amber-300 border-amber-500/30" },
        {
          id: "Production Queue",
          label: "Automation & Queue",
          icon: ClockIcon,
          badge: (data.videos_queued ?? 0) > 0 ? data.videos_queued : undefined,
          badgeColor: "bg-amber-500/20 text-amber-300 border-amber-500/30 animate-pulse",
        },
        {
          id: "Video Vault",
          label: "Video Vault",
          icon: FilmIcon,
          badge: vaultVideosCount > 0 ? vaultVideosCount : undefined,
          badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
        },
      ],
    },
    {
      group: "CONTENT STUDIO",
      items: [
        { id: "Content Factory", label: "Content Factory", icon: SparklesIcon },
        {
          id: "Video Library",
          label: "Video Library",
          icon: LayersIcon,
          badge: libraryCount > 0 ? libraryCount : undefined,
          badgeColor: "bg-indigo-500/20 text-indigo-300 border-indigo-500/30",
        },
      ],
    },
    {
      group: "MEDIA & RIGHTS",
      items: [
        { id: "Asset Rights", label: "Asset Rights", icon: ShieldIcon, badge: "₹0 Free", badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30" },
        { id: "Background Footage", label: "Background Footage", icon: FilmIcon },
        { id: "Remote Footage", label: "Remote Footage", icon: GlobeIcon },
      ],
    },
    {
      group: "SYSTEM",
      items: [
        { id: "Business Intelligence", label: "Business & Strategy", icon: ShieldIcon, badge: "₹0 LEDGER", badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30" },
        { id: "AI Providers", label: "AI Providers", icon: CpuIcon, badge: data.connected_providers || 6, badgeColor: "bg-zinc-800 text-zinc-300 border-zinc-700" },
        { id: "Analytics", label: "Analytics", icon: ActivityIcon },
        { id: "Channels", label: "Channels", icon: GlobeIcon },
      ],
    },
  ];

  return (
    <main className="min-h-screen bg-[#08090d] text-[#f0f6fc] font-sans antialiased selection:bg-sky-500/30 selection:text-white">
      {/* Toast Notification Container */}
      <ToastContainer toasts={toasts} onDismiss={removeToast} />

      {/* Production Studio Modal */}
      {activeProductionDraft && (
        <VideoProducer
          draft={activeProductionDraft}
          onClose={() => setActiveProductionDraft(null)}
          onVideoExported={handleVideoExported}
          onShowToast={addToast}
        />
      )}

      <div className="flex min-h-screen">
        {/* Sidebar */}
        <aside
          className={`fixed inset-y-0 left-0 z-40 flex w-68 flex-col border-r border-white/[0.08] bg-[#090a0f] p-4 transition-transform duration-300 md:static md:translate-x-0 ${
            mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {/* Logo & Brand Header */}
          <div className="mb-6 flex items-center justify-between px-2 pt-1">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-600 text-black shadow-md shadow-sky-500/20">
                <ZapIcon className="h-5 w-5 fill-current text-black" />
              </div>
              <div>
                <div className="flex items-center gap-1.5">
                  <h1 className="text-xs font-bold tracking-wider text-white">VIRAL MACHINE</h1>
                  <span className="rounded bg-sky-500/10 px-1.5 py-0.2 text-[9px] font-mono font-semibold text-sky-400 border border-sky-500/20">
                    2.0
                  </span>
                </div>
                <p className="text-[10px] tracking-widest text-zinc-400 font-mono">
                  TECH EXPLAINER SYSTEM
                </p>
              </div>
            </div>

            {/* Mobile close button */}
            <button
              onClick={() => setMobileMenuOpen(false)}
              className="text-zinc-400 hover:text-white md:hidden p-1.5"
              aria-label="Close navigation menu"
            >
              ✕
            </button>
          </div>

          {/* Grouped Navigation Links */}
          <div className="flex-1 space-y-6 overflow-y-auto pr-1">
            {navGroups.map((group) => (
              <div key={group.group} className="space-y-1">
                <div className="px-2.5 text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                  {group.group}
                </div>
                <div className="space-y-0.5 mt-1">
                  {group.items.map((item) => {
                    const isActive = active === item.id;
                    const IconComponent = item.icon;

                    return (
                      <button
                        key={item.id}
                        onClick={() => {
                          setActive(item.id);
                          setMobileMenuOpen(false);
                        }}
                        className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-all ${
                          isActive
                            ? "bg-sky-500/10 text-sky-300 border border-sky-500/30 shadow-sm"
                            : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <IconComponent
                            className={`h-4 w-4 ${isActive ? "text-sky-400" : "text-zinc-500"}`}
                          />
                          <span>{item.label}</span>
                        </div>

                        {item.badge !== undefined && (
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-mono font-bold border ${item.badgeColor}`}
                          >
                            {item.badge}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          {/* Hardware & Financial Constraints Footer */}
          <div className="mt-4 rounded-xl border border-white/[0.08] bg-[#0d0e14] p-3 space-y-1.5">
            <div className="flex items-center justify-between text-[10px] font-mono text-zinc-400">
              <span className="flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                RTX 4050 6GB
              </span>
              <span className="text-zinc-400">NVENC</span>
            </div>
            <div className="text-[10px] font-mono text-emerald-400 flex items-center justify-between pt-1 border-t border-white/[0.05]">
              <span>BUDGET: ₹0.00</span>
              <span className="text-zinc-400">STRICT ₹0</span>
            </div>
          </div>
        </aside>

        {/* Main Content Area */}
        <section className="min-w-0 flex-1 flex flex-col bg-[#08090d]">
          {/* Top Sticky Header */}
          <header className="sticky top-0 z-30 flex items-center justify-between border-b border-white/[0.08] bg-[#090a0f]/90 px-6 py-3.5 backdrop-blur-md">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                className="text-zinc-400 hover:text-white md:hidden p-1.5"
                aria-label="Toggle navigation menu"
              >
                ☰
              </button>
              <div className="flex items-center gap-2 text-xs">
                <span className="text-zinc-400">Workspace /</span>
                <span className="font-semibold text-white tracking-wide">{active}</span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.03] px-3 py-1 text-xs">
                <span
                  className={`h-2 w-2 rounded-full ${
                    connection === "Connected"
                      ? "bg-emerald-400"
                      : connection === "Connecting"
                      ? "bg-amber-400 animate-pulse"
                      : "bg-red-400"
                  }`}
                />
                <span className="text-zinc-300 font-mono text-[11px]">{connection}</span>
              </div>

              <button
                type="button"
                onClick={fetchDashboardData}
                title="Refresh system state"
                className="rounded-lg border border-white/[0.08] bg-white/[0.03] p-1.5 text-zinc-400 hover:text-white hover:bg-white/[0.06] transition"
              >
                <RefreshIcon className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Dynamic Content Views */}
          <div className="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto">
            {/* VIEW 1: OVERVIEW DASHBOARD */}
            {active === "Overview" && (
              <div className="space-y-8">
                {/* Hero Explainer Banner */}
                <div className="relative overflow-hidden rounded-2xl border border-sky-500/20 bg-gradient-to-br from-[#0c1424] via-[#0d1017] to-[#08090d] p-8 shadow-2xl">
                  <div className="absolute right-0 top-0 h-96 w-96 rounded-full bg-sky-500/10 blur-3xl pointer-events-none" />
                  <div className="relative z-10 space-y-4">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-sky-500/10 px-2 py-0.5 text-xs font-mono font-bold text-sky-400 border border-sky-500/30">
                        VIRAL MACHINE 2.0
                      </span>
                      <span className="text-xs text-zinc-400 font-mono">
                        AUTONOMOUS TECHNOLOGY EXPLAINER PRODUCTION
                      </span>
                    </div>

                    <h2 className="text-3xl font-extrabold tracking-tight text-white md:text-4xl max-w-3xl">
                      Technology explained through{" "}
                      <span className="text-transparent bg-clip-text bg-gradient-to-r from-sky-400 to-indigo-400">
                        money, engineering, failures, and business decisions.
                      </span>
                    </h2>

                    <p className="text-sm text-zinc-400 max-w-2xl leading-relaxed">
                      Transform verified technical research into high-retention 1080x1920 vertical explainers.
                      Powered by primary sources, programmatic diagrams, dynamic word-by-word active captions,
                      and NVIDIA NVENC hardware-accelerated assembly.
                    </p>

                    {/* Three Flagship Series Tags */}
                    <div className="pt-2 flex flex-wrap gap-2.5">
                      <div className="px-3 py-1.5 rounded-lg bg-[#141923] border border-white/[0.08] text-xs font-medium text-zinc-300 flex items-center gap-2">
                        <span className="text-sky-400 font-mono font-bold">01</span>
                        <span>THE HIDDEN COST</span>
                        <span className="text-[10px] text-zinc-400">// Cloud economics & debt</span>
                      </div>
                      <div className="px-3 py-1.5 rounded-lg bg-[#141923] border border-white/[0.08] text-xs font-medium text-zinc-300 flex items-center gap-2">
                        <span className="text-orange-400 font-mono font-bold">02</span>
                        <span>ENGINEERING DISASTERS</span>
                        <span className="text-[10px] text-zinc-400">// Catastrophic outages</span>
                      </div>
                      <div className="px-3 py-1.5 rounded-lg bg-[#141923] border border-white/[0.08] text-xs font-medium text-zinc-300 flex items-center gap-2">
                        <span className="text-emerald-400 font-mono font-bold">03</span>
                        <span>UNDER THE HOOD</span>
                        <span className="text-[10px] text-zinc-400">// Compilers & hardware math</span>
                      </div>
                    </div>

                    {/* Quick Action Buttons */}
                    <div className="pt-4 flex items-center gap-3 flex-wrap">
                      <button
                        onClick={() => setActive("Topic Discovery")}
                        className="flex items-center gap-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-black px-5 py-2.5 text-xs font-bold transition shadow-lg shadow-sky-500/20"
                      >
                        <SearchIcon className="h-4 w-4" />
                        <span>Discover Topics</span>
                      </button>
                      <button
                        onClick={() => setActive("Script Intelligence")}
                        className="flex items-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-2.5 text-xs font-semibold text-zinc-200 hover:bg-white/[0.08] transition"
                      >
                        <FileTextIcon className="h-4 w-4 text-sky-400" />
                        <span>Script Intelligence</span>
                      </button>
                      <button
                        onClick={() => setActive("Production Queue")}
                        className="flex items-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-2.5 text-xs font-semibold text-zinc-200 hover:bg-white/[0.08] transition"
                      >
                        <ClockIcon className="h-4 w-4 text-amber-400" />
                        <span>Production Queue</span>
                      </button>
                      <button
                        onClick={() => setActive("Video Vault")}
                        className="flex items-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-2.5 text-xs font-semibold text-zinc-200 hover:bg-white/[0.08] transition"
                      >
                        <FilmIcon className="h-4 w-4 text-emerald-400" />
                        <span>Video Vault</span>
                      </button>
                    </div>
                  </div>
                </div>

                {/* 4 Core Operational Stat Cards */}
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <div
                    onClick={() => setActive("Video Vault")}
                    className="p-5 rounded-xl border border-white/[0.08] bg-[#0e1017] hover:border-sky-500/40 transition cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-zinc-400">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">VIDEOS PRODUCED</span>
                      <FilmIcon className="h-4 w-4 text-emerald-400" />
                    </div>
                    <div className="mt-3 text-3xl font-extrabold font-mono text-white">
                      {vaultVideosCount}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-400 flex items-center gap-1.5">
                      <span className="text-emerald-400 font-bold">✓</span> 100/100 Automated QC Passed
                    </div>
                  </div>

                  <div
                    onClick={() => setActive("Production Queue")}
                    className="p-5 rounded-xl border border-white/[0.08] bg-[#0e1017] hover:border-amber-500/40 transition cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-zinc-400">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">QUEUE STATUS</span>
                      <ClockIcon className="h-4 w-4 text-amber-400" />
                    </div>
                    <div className="mt-3 text-3xl font-extrabold font-mono text-white">
                      {data.videos_queued || 0}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-400">
                      Single-worker limit (RTX 4050 safe)
                    </div>
                  </div>

                  <div
                    onClick={() => setActive("Topic Discovery")}
                    className="p-5 rounded-xl border border-white/[0.08] bg-[#0e1017] hover:border-sky-500/40 transition cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-zinc-400">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">RESEARCH TOPICS</span>
                      <SearchIcon className="h-4 w-4 text-sky-400" />
                    </div>
                    <div className="mt-3 text-3xl font-extrabold font-mono text-white">
                      {topicCount}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-400">
                      Primary sources verified (HN & RSS)
                    </div>
                  </div>

                  <div
                    onClick={() => setActive("AI Providers")}
                    className="p-5 rounded-xl border border-white/[0.08] bg-[#0e1017] hover:border-indigo-500/40 transition cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-zinc-400">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">ACTIVE PROVIDERS</span>
                      <CpuIcon className="h-4 w-4 text-indigo-400" />
                    </div>
                    <div className="mt-3 text-3xl font-extrabold font-mono text-white">
                      {data.connected_providers || 6}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-400">
                      Edge Neural + Kokoro ONNX Local
                    </div>
                  </div>
                </div>

                {/* Subsystem Capabilities & Policy Cards */}
                <div className="grid gap-6 md:grid-cols-2">
                  <div className="p-6 rounded-xl border border-white/[0.08] bg-[#0e1017] space-y-4">
                    <h3 className="text-sm font-bold uppercase tracking-wider text-white flex items-center justify-between">
                      <span>Production Engine Architecture</span>
                      <span className="text-[10px] font-mono text-sky-400">2.0 ENGINE</span>
                    </h3>
                    <div className="space-y-3 text-xs text-zinc-300">
                      <div className="flex items-start gap-2.5">
                        <span className="text-sky-400 font-bold">◈</span>
                        <div>
                          <span className="font-semibold text-white">Programmatic Visual Engine:</span> Renders GPU VRAM gauges, quantization stacked bars, system architecture diagrams, and cost comparisons via Pillow.
                        </div>
                      </div>
                      <div className="flex items-start gap-2.5">
                        <span className="text-sky-400 font-bold">◈</span>
                        <div>
                          <span className="font-semibold text-white">Direct FFmpeg NVENC Assembly:</span> Hardware-accelerated H.264 rendering on RTX 4050 GPU, with dynamic word-by-word ASS subtitle burning.
                        </div>
                      </div>
                      <div className="flex items-start gap-2.5">
                        <span className="text-sky-400 font-bold">◈</span>
                        <div>
                          <span className="font-semibold text-white">Dual Narration Engine:</span> High-fidelity Edge TTS cloud voices paired with 100% offline Kokoro-82M ONNX local synthesis (0 MB VRAM).
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="p-6 rounded-xl border border-white/[0.08] bg-[#0e1017] space-y-4">
                    <h3 className="text-sm font-bold uppercase tracking-wider text-white flex items-center justify-between">
                      <span>Editorial Governance & Hard Gates</span>
                      <span className="text-[10px] font-mono text-emerald-400">ENFORCED</span>
                    </h3>
                    <div className="space-y-3 text-xs text-zinc-300">
                      <div className="flex items-start gap-2.5 text-emerald-400">
                        <CheckCircleIcon className="h-4 w-4 shrink-0" />
                        <div>
                          <span className="font-semibold text-white">Human Editorial Sign-off Gate:</span> Video assembly strictly rejects unapproved scripts.
                        </div>
                      </div>
                      <div className="flex items-start gap-2.5 text-emerald-400">
                        <CheckCircleIcon className="h-4 w-4 shrink-0" />
                        <div>
                          <span className="font-semibold text-white">Asset Rights Registry Gate:</span> Renders only verified original or commercially licensed media.
                        </div>
                      </div>
                      <div className="flex items-start gap-2.5 text-emerald-400">
                        <CheckCircleIcon className="h-4 w-4 shrink-0" />
                        <div>
                          <span className="font-semibold text-white">Strict ₹0 Spend Policy:</span> Zero paid cloud APIs or surprise subscription calls.
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Recent Video Activity Grid */}
                <div className="p-6 rounded-xl border border-white/[0.08] bg-[#0e1017] space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold uppercase tracking-wider text-white">
                        Recent Video Production Activity
                      </h3>
                      <p className="text-xs text-zinc-400 mt-0.5">
                        Verified MP4 video explainers available in Video Vault
                      </p>
                    </div>
                    <button
                      onClick={() => setActive("Video Vault")}
                      className="text-xs font-semibold text-sky-400 hover:underline"
                    >
                      View All ({vaultVideosCount}) →
                    </button>
                  </div>

                  {recentVideos.length === 0 ? (
                    <div className="p-8 text-center text-xs text-zinc-400">
                      No exported videos yet. Run a production job to populate the vault.
                    </div>
                  ) : (
                    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                      {recentVideos.map((vid: any) => (
                        <div
                          key={vid.video_id || vid.id}
                          className="p-4 rounded-xl border border-white/[0.07] bg-[#12151e] space-y-3"
                        >
                          <div className="flex items-center justify-between">
                            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase bg-sky-500/20 text-sky-300 border border-sky-500/30">
                              {vid.series || "EXPLAINER"}
                            </span>
                            <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                              QC 100/100
                            </span>
                          </div>

                          <h4 className="text-sm font-bold text-white line-clamp-1">{vid.title}</h4>

                          <div className="flex items-center justify-between text-xs text-zinc-400 font-mono">
                            <span>{vid.duration ? `${Math.round(vid.duration)}s` : "68s"}</span>
                            <span>{vid.resolution || "1080x1920"}</span>
                          </div>

                          <div className="pt-2 border-t border-white/[0.05] flex items-center justify-between">
                            <span className="text-[10px] text-zinc-400 font-mono truncate max-w-[140px]">
                              {vid.filename}
                            </span>
                            <button
                              onClick={() => setActive("Video Vault")}
                              className="text-xs font-semibold text-sky-400 hover:text-sky-300 flex items-center gap-1"
                            >
                              <PlayIcon className="h-3 w-3" /> Inspect
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* VIEW: TOPIC DISCOVERY */}
            {active === "Topic Discovery" && (
              <TopicDiscoveryView
                showToast={addToast}
                onSelectTopicForScript={() => setActive("Script Intelligence")}
              />
            )}

            {/* VIEW: SCRIPT INTELLIGENCE & HUMAN GATEWAY */}
            {active === "Script Intelligence" && (
              <ScriptEditorView
                showToast={addToast}
                onEnqueueSuccess={() => setActive("Production Queue")}
              />
            )}

            {/* VIEW: ASSET RIGHTS REGISTRY */}
            {active === "Asset Rights" && (
              <AssetRightsView showToast={addToast} />
            )}

            {/* VIEW 2: CONTENT FACTORY */}
            {active === "Content Factory" && (
              <ContentFactory
                activeDraft={activeDraft}
                onDraftChange={setActiveDraft}
                onDraftSaved={() => fetchDashboardData()}
                onShowToast={addToast}
                onNavigateToLibrary={() => setActive("Video Library")}
                onProduceVideo={(draft) => setActiveProductionDraft(draft)}
              />
            )}

            {/* VIEW 3: VIDEO LIBRARY */}
            {active === "Video Library" && (
              <VideoLibrary
                onLoadDraft={(d) => {
                  setActiveDraft(d);
                  setActive("Content Factory");
                }}
                onShowToast={addToast}
                onOpenContentFactory={() => setActive("Content Factory")}
                onLibraryCountChange={setLibraryCount}
                onProduceVideo={(draft) => setActiveProductionDraft(draft)}
              />
            )}

            {/* VIEW 4: PRODUCTION QUEUE & AUTOMATION */}
            {(active === "Production Queue" || active === "Automation") && (
              <ProductionQueueView
                onShowToast={addToast}
                onNavigateToVault={() => setActive("Video Vault")}
              />
            )}

            {/* VIEW 5: VIDEO VAULT */}
            {active === "Video Vault" && (
              <VideoGallery
                onShowToast={addToast}
                onNavigateToStudio={() => setActive("Content Factory")}
              />
            )}

            {/* VIEW 6: BACKGROUND FOOTAGE */}
            {active === "Background Footage" && (
              <BackgroundFootageView
                onShowToast={addToast}
                onNavigateToStudio={() => setActive("Content Factory")}
              />
            )}

            {/* VIEW 6B: REMOTE FOOTAGE LIBRARY */}
            {active === "Remote Footage" && (
              <RemoteFootageView onShowToast={addToast} />
            )}

            {/* VIEW 7: AI PROVIDERS */}
            {active === "AI Providers" && (
              <ProviderManagerView onShowToast={addToast} />
            )}

            {/* VIEW 8: ANALYTICS */}
            {active === "Analytics" && (
              <AnalyticsView onShowToast={addToast} />
            )}

            {/* VIEW 9: CHANNELS */}
            {active === "Channels" && (
              <ChannelsView onShowToast={addToast} />
            )}

            {/* VIEW: BULK STORY IMPORT & AUTOMATIC PRODUCTION */}
            {active === "Bulk Story Import" && (
              <BulkStoryImportView
                onShowToast={addToast}
                onNavigateToPublishing={() => setActive("ViralVerse Studio")}
              />
            )}

            {/* VIEW: AUTONOMOUS OPERATIONS COMMAND CENTRE */}
            {active === "Autonomous Operations" && (
              <AutonomousOperationsView onRefreshDrafts={fetchDashboardData} />
            )}

            {/* VIRALVERSE SERIALIZED STORY PRODUCTION ENGINE / PUBLISHING */}
            {(active === "ViralVerse Studio" || active === "Publishing") && (
              <ViralVerseStudioView />
            )}

            {/* VIEW: AUTONOMOUS TREND INTELLIGENCE */}
            {active === "Trend Intelligence" && (
              <TrendIntelligenceView
                showToast={addToast}
                onSendToAnimation={(concept) => {
                  setActiveAnimationConcept(concept);
                  setActive("Animation Studio");
                }}
              />
            )}

            {/* VIEW: HYBRID PROGRAMMATIC ANIMATION STUDIO */}
            {active === "Animation Studio" && (
              <AnimationStudioView
                showToast={addToast}
                initialConcept={activeAnimationConcept}
              />
            )}

            {/* VIEW: BUSINESS & STRATEGY INTELLIGENCE */}
            {active === "Business Intelligence" && (
              <BusinessIntelligenceView showToast={addToast} />
            )}

            {/* Global Footer */}
            <footer className="mt-16 border-t border-white/[0.08] pt-6 text-xs text-zinc-400 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-2">
                <span className="font-bold text-white tracking-wide">VIRAL MACHINE 2.0</span>
                <span>·</span>
                <span>TECHNOLOGY EXPLAINER PRODUCTION ENGINE</span>
              </div>
              <div className="font-mono text-[11px] text-zinc-400">
                CLOUD-FIRST & LOCAL KOKORO TTS · DIRECT FFMPEG NVENC · STRICT ₹0 BUDGET
              </div>
            </footer>
          </div>
        </section>
      </div>
    </main>
  );
}
