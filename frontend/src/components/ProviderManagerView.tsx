"use client";

import React, { useState, useEffect } from "react";
import { SystemProvidersStatus } from "@/types/content";
import {
  ShieldIcon,
  RefreshIcon,
  CheckIcon,
  SpinnerIcon,
} from "./Icons";

type ProviderManagerViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
};

export function ProviderManagerView({ onShowToast }: ProviderManagerViewProps) {
  const [status, setStatus] = useState<SystemProvidersStatus | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [geminiKeyInput, setGeminiKeyInput] = useState<string>("");
  const [isSavingKey, setIsSavingKey] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);

  const fetchStatus = () => {
    setIsRefreshing(true);
    fetch("http://127.0.0.1:8000/api/providers/status")
      .then((res) => (res.ok ? res.json() : null))
      .then((data: SystemProvidersStatus | null) => {
        if (data) setStatus(data);
      })
      .finally(() => {
        setIsLoading(false);
        setIsRefreshing(false);
      });
  };

  useEffect(() => {
    let ignore = false;
    fetch("http://127.0.0.1:8000/api/providers/status")
      .then((res) => (res.ok ? res.json() : null))
      .then((data: SystemProvidersStatus | null) => {
        if (!ignore && data) {
          setStatus(data);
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

  const handleRefreshHealth = async () => {
    setIsRefreshing(true);
    try {
      await fetch("http://127.0.0.1:8000/api/providers/health");
      fetchStatus();
      onShowToast("success", "Health Checks Completed", "Provider statuses updated.");
    } catch {
      onShowToast("error", "Health Check Failed", "Unable to ping providers.");
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleSaveGeminiKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!geminiKeyInput.trim() || geminiKeyInput.trim().length < 10) {
      onShowToast("error", "Invalid API Key", "Gemini API key must be at least 10 characters.");
      return;
    }

    setIsSavingKey(true);
    try {
      const response = await fetch("http://127.0.0.1:8000/api/providers/gemini-key", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: geminiKeyInput.trim() }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || "Failed to configure key.");
      }

      const res = await response.json();
      setGeminiKeyInput("");
      fetchStatus();
      onShowToast("success", "Gemini API Configured", res.message || "Key saved successfully.");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to save key.";
      onShowToast("error", "Key Configuration Failed", msg);
    } finally {
      setIsSavingKey(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span className="text-violet-400">⌘</span> AI Providers & Engine Routing
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Cloud-first multi-provider generation with automated local fallback and strict ₹0 spend enforcement.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRefreshHealth}
          disabled={isRefreshing}
          className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
        >
          <RefreshIcon className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
          <span>Ping Health</span>
        </button>
      </div>

      {/* Strict ₹0 Spending Policy Banner */}
      <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-r from-emerald-500/[0.08] via-emerald-500/[0.03] to-transparent p-5">
        <div className="flex items-start gap-3.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            <ShieldIcon className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-emerald-300">
              Strict ₹0 Spending Policy Enforced
            </h4>
            <p className="mt-1 text-xs text-zinc-400 leading-relaxed max-w-2xl">
              All cloud providers operate strictly within official free quotas (e.g. Google AI Studio 15 RPM free tier, Edge Neural TTS, Pollinations AI). Any call requiring paid billing is permanently blocked by the provider manager. Total system expenditure:{" "}
              <strong className="text-emerald-300 font-mono">₹0.00</strong>.
            </p>
          </div>
        </div>
      </div>

      {/* Loading state */}
      {isLoading && !status && (
        <div className="flex items-center justify-center p-12 text-zinc-500 gap-2">
          <SpinnerIcon className="w-5 h-5 animate-spin text-violet-400" />
          <span className="text-xs">Checking provider health & routes...</span>
        </div>
      )}

      {/* Active Generation Routes */}
      {status && (
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-4">
          <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
            Active Generation Routes (Cloud-First Priority)
          </h3>

          <div className="grid gap-3 sm:grid-cols-3">
            {[
              {
                capability: "Script Generation",
                active: status.active_routes["text_generation"] || "Local Algorithmic Engine",
                fallback: "Local Algorithmic Templates",
              },
              {
                capability: "Voiceover Synthesis",
                active: status.active_routes["voiceover"] || "Edge Neural Voice (Cloud)",
                fallback: "Local Procedural Audio",
              },
              {
                capability: "Scene Visuals",
                active: status.active_routes["image_generation"] || "Pollinations AI (Cloud)",
                fallback: "Local Pillow Procedural Renderer",
              },
            ].map((route) => (
              <div
                key={route.capability}
                className="rounded-xl border border-white/[0.06] bg-[#0a0b10] p-4 flex flex-col justify-between"
              >
                <div>
                  <span className="text-[10px] font-bold text-violet-400 uppercase tracking-wider">
                    {route.capability}
                  </span>
                  <p className="mt-1.5 text-xs font-bold text-white leading-snug">
                    {route.active}
                  </p>
                </div>
                <p className="mt-3 text-[10px] text-zinc-500 font-mono">
                  Fallback: {route.fallback}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Google Gemini API Configuration Card */}
      <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 shadow-xl space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-white tracking-wide">
              Google Gemini API (Official Free Tier)
            </h3>
            <p className="text-xs text-zinc-400 mt-0.5">
              Connect Google AI Studio developer API key for enhanced script generation (15 RPM free).
            </p>
          </div>
          <span className="rounded-md border border-violet-500/30 bg-violet-500/10 px-2.5 py-1 text-[10px] font-mono font-bold text-violet-300">
            15 RPM FREE
          </span>
        </div>

        {/* Note distinguishing Subscription vs API */}
        <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.04] p-3 text-xs text-amber-200/90 leading-relaxed">
          <strong>Important Architecture Note:</strong> Google AI Studio provides the developer API key for programmatic automation. Consumer Google One / Gemini Advanced web subscriptions are separate and do not provide developer API endpoints. You can obtain a free developer key at <a href="https://aistudio.google.com" target="_blank" rel="noreferrer" className="underline font-semibold hover:text-white">aistudio.google.com</a>.
        </div>

        <form onSubmit={handleSaveGeminiKey} className="flex flex-col sm:flex-row gap-3">
          <input
            type="password"
            value={geminiKeyInput}
            onChange={(e) => setGeminiKeyInput(e.target.value)}
            placeholder="Paste your Google AI Studio API key (AIzaSy...)"
            className="flex-1 rounded-xl border border-white/[0.08] bg-[#090a0f] px-3.5 py-2.5 text-xs text-white placeholder-zinc-600 focus:border-violet-500 focus:outline-none transition font-mono"
          />
          <button
            type="submit"
            disabled={isSavingKey}
            className="rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-semibold text-white shadow-md transition disabled:opacity-50 flex items-center justify-center gap-2 cursor-pointer"
          >
            {isSavingKey ? <SpinnerIcon className="w-3.5 h-3.5" /> : <CheckIcon className="w-3.5 h-3.5" />}
            <span>Save Key</span>
          </button>
        </form>
      </div>

      {/* Provider Details Grid */}
      {status && (
        <div className="space-y-4">
          <h3 className="text-xs font-bold tracking-wider text-zinc-400 uppercase">
            Registered Provider Engines ({status.providers.length} Total)
          </h3>

          <div className="grid gap-3 sm:grid-cols-2">
            {status.providers.map((p) => {
              const isHealthy = p.health === "healthy";
              const isUnconfigured = p.health === "unconfigured";

              return (
                <div
                  key={p.id}
                  className="rounded-xl border border-white/[0.06] bg-[#0f1016] p-4 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-bold text-white">{p.name}</span>
                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${
                          isHealthy
                            ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                            : isUnconfigured
                            ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                            : "border-red-500/30 bg-red-500/10 text-red-300"
                        }`}
                      >
                        {p.health.toUpperCase()}
                      </span>
                    </div>

                    <p className="text-xs text-zinc-400 leading-relaxed mb-3">
                      {p.description}
                    </p>
                  </div>

                  <div className="pt-2.5 border-t border-white/[0.04] flex items-center justify-between text-[10px] text-zinc-500 font-mono">
                    <span>Priority: {p.priority}</span>
                    <span>Tier: {p.tier}</span>
                    <span>Cost: ₹0.00</span>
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
