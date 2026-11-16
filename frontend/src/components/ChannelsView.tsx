"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  GlobeIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  ShieldIcon,
  RefreshIcon,
  SpinnerIcon,
  ZapIcon,
  TerminalIcon,
  CheckIcon,
} from "./Icons";

type ChannelsViewProps = {
  onShowToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
};

interface YouTubeAccount {
  active_account: string;
  channel_handle: string;
  channel_name: string;
  platform: string;
  authenticated: boolean;
  status: string;
  required_scopes: string[];
  credentials_file: string;
  account1_token_preserved: boolean;
  account2_token_present: boolean;
  safe_default_privacy: string;
  setup_instructions: string[];
}

interface InstagramAccount {
  account_handle: string;
  account_name: string;
  platform: string;
  authenticated: boolean;
  status: string;
  required_permissions: string[];
  credentials_file: string;
  setup_instructions: string[];
}

interface AccountsApiResponse {
  status: string;
  dry_run_mode_enforced: boolean;
  staging_count: number;
  emergency_stop: {
    is_emergency_stopped: boolean;
    status: string;
    details?: any;
  };
  accounts: {
    youtube: YouTubeAccount;
    instagram: InstagramAccount;
  };
}

export function ChannelsView({ onShowToast }: ChannelsViewProps) {
  const [data, setData] = useState<AccountsApiResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [isTesting, setIsTesting] = useState<boolean>(false);
  const [testResults, setTestResults] = useState<any | null>(null);
  const [expandedInstructions, setExpandedInstructions] = useState<"youtube" | "instagram" | null>(null);
  const [emergencyActionPending, setEmergencyActionPending] = useState<boolean>(false);

  const fetchAccounts = useCallback(() => {
    setIsRefreshing(true);
    fetch("http://127.0.0.1:8000/api/publish/accounts")
      .then((res) => {
        if (!res.ok) throw new Error("Failed to load channel configurations");
        return res.json();
      })
      .then((resData: AccountsApiResponse) => {
        if (resData.status === "success") {
          setData(resData);
        }
      })
      .catch((err) => {
        onShowToast("error", "Channel Error", err.message || "Failed to fetch accounts");
      })
      .finally(() => {
        setIsLoading(false);
        setIsRefreshing(false);
      });
  }, [onShowToast]);

  useEffect(() => {
    fetchAccounts();
  }, [fetchAccounts]);

  const handleRunDiagnostic = async () => {
    setIsTesting(true);
    setTestResults(null);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/publish/test-connection", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const resData = await res.json();
      if (resData.status === "success") {
        setTestResults(resData);
        onShowToast("success", "Diagnostics Complete", "Live channels and quota verified.");
        fetchAccounts();
      } else {
        throw new Error(resData.detail || "Diagnostic check failed");
      }
    } catch (err: any) {
      onShowToast("error", "Diagnostic Error", err.message || "Failed to execute diagnostic test");
    } finally {
      setIsTesting(false);
    }
  };

  const handleToggleEmergencyStop = async () => {
    if (!data) return;
    const isEngaged = data.emergency_stop.is_emergency_stopped;
    setEmergencyActionPending(true);

    try {
      if (isEngaged) {
        const res = await fetch("http://127.0.0.1:8000/api/publish/emergency-resume", {
          method: "POST",
        });
        const resData = await res.json();
        onShowToast("success", "Emergency Halt Lifted", "Normal publishing operations restored.");
      } else {
        if (!confirm("ENGAGE GLOBAL EMERGENCY STOP?\n\nThis will immediately freeze all publishing actions across all channels.")) {
          setEmergencyActionPending(false);
          return;
        }
        const res = await fetch("http://127.0.0.1:8000/api/publish/emergency-stop", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reason: "Emergency halt triggered via Channels UI" }),
        });
        const resData = await res.json();
        onShowToast("warning", "Emergency Stop Engaged", "All publishing is frozen.");
      }
      fetchAccounts();
    } catch (err: any) {
      onShowToast("error", "Action Failed", err.message || "Could not change emergency stop state");
    } finally {
      setEmergencyActionPending(false);
    }
  };

  if (isLoading && !data) {
    return (
      <div className="flex items-center justify-center p-16 text-zinc-500 gap-2">
        <SpinnerIcon className="w-5 h-5 text-sky-400 animate-spin" />
        <span className="text-xs">Loading channel configurations...</span>
      </div>
    );
  }

  const yt = data?.accounts.youtube;
  const ig = data?.accounts.instagram;
  const isEmergency = data?.emergency_stop.is_emergency_stopped;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.07] pb-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <GlobeIcon className="w-5 h-5 text-sky-400" /> Distribution Channels & Targets
          </h2>
          <p className="mt-1 text-xs text-zinc-400">
            Real target channel credentials, Google Cloud OAuth routing, Meta Graph API status, and safety gates.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={handleRunDiagnostic}
            disabled={isTesting}
            className="flex items-center gap-2 rounded-xl border border-sky-500/30 bg-sky-500/10 px-3.5 py-2 text-xs font-semibold text-sky-300 hover:bg-sky-500/20 transition disabled:opacity-50"
          >
            {isTesting ? <SpinnerIcon className="w-3.5 h-3.5 animate-spin" /> : <ZapIcon className="w-3.5 h-3.5 text-sky-400" />}
            <span>{isTesting ? "Verifying Targets..." : "Test Connection & Quota"}</span>
          </button>

          <button
            type="button"
            onClick={fetchAccounts}
            disabled={isRefreshing}
            className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-white transition disabled:opacity-50"
          >
            <RefreshIcon className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Operational Safety Banner */}
      <div className={`p-4 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-4 ${
        isEmergency
          ? "bg-rose-950/40 border-rose-600/50 text-rose-200"
          : "bg-emerald-950/20 border-emerald-500/30 text-emerald-300"
      }`}>
        <div className="flex items-center gap-3">
          <ShieldIcon className={`w-6 h-6 ${isEmergency ? "text-rose-400 animate-pulse" : "text-emerald-400"}`} />
          <div>
            <div className="text-sm font-bold flex items-center gap-2">
              <span>{isEmergency ? "GLOBAL EMERGENCY STOP ACTIVE" : "SAFETY GATES ENFORCED & OPERATIONAL"}</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-black/40 border border-current">
                {isEmergency ? "PUBLISHING BLOCKED" : "HUMAN APPROVAL REQUIRED"}
              </span>
            </div>
            <p className="text-xs text-zinc-400 mt-0.5">
              Strict ₹0 Spend Policy · Unattended publishing disabled · Safe default privacy: Private · Staged Drafts: {data?.staging_count ?? 0}
            </p>
          </div>
        </div>

        <button
          onClick={handleToggleEmergencyStop}
          disabled={emergencyActionPending}
          className={`px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 shrink-0 ${
            isEmergency
              ? "bg-emerald-600 text-white hover:bg-emerald-500 shadow-md shadow-emerald-900/30"
              : "bg-rose-600/20 text-rose-300 border border-rose-500/40 hover:bg-rose-600 hover:text-white"
          }`}
        >
          {emergencyActionPending && <SpinnerIcon className="w-3.5 h-3.5 animate-spin" />}
          <span>{isEmergency ? "Lift Emergency Halt" : "Engage Emergency Stop"}</span>
        </button>
      </div>

      {/* Target Channel Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* YouTube Target */}
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-red-500/20 border border-red-500/30 flex items-center justify-center text-red-400 font-bold text-sm">
                YT
              </div>
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <span>YouTube Shorts</span>
                  {yt?.authenticated ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
                      <CheckCircleIcon className="w-3 h-3" /> Connected
                    </span>
                  ) : (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 flex items-center gap-1">
                      <AlertCircleIcon className="w-3 h-3" /> Action Required
                    </span>
                  )}
                </h3>
                <p className="text-xs text-zinc-400 font-mono">
                  {yt?.channel_handle || "@hitverse001"} ({yt?.channel_name || "Hit-Verse"})
                </p>
              </div>
            </div>

            <span className="text-[10px] font-mono px-2 py-1 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
              Account 2 Active
            </span>
          </div>

          <div className="space-y-2.5 text-xs border-t border-white/[0.06] pt-4">
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Target Channel ID:</span>
              <span className="font-mono text-zinc-200">UCHhRxmRU8Dgkzn0NzY9bpVA</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">OAuth Credential File:</span>
              <span className="font-mono text-zinc-200">{yt?.credentials_file}</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Account 1 Token Backup:</span>
              <span className="text-emerald-400 font-semibold flex items-center gap-1">
                <CheckIcon className="w-3 h-3" /> Preserved Safely
              </span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Free Quota Allocation:</span>
              <span className="font-mono text-zinc-200">10,000 units/day (₹0.00 spend)</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Default Upload Privacy:</span>
              <span className="font-mono text-amber-300 uppercase">Private (Approval Gate)</span>
            </div>
          </div>

          <div className="border-t border-white/[0.06] pt-3 flex items-center justify-between">
            <button
              onClick={() => setExpandedInstructions(expandedInstructions === "youtube" ? null : "youtube")}
              className="text-xs text-sky-400 hover:text-sky-300 font-medium"
            >
              {expandedInstructions === "youtube" ? "Hide Setup Instructions ▲" : "View Setup & Scope Details ▼"}
            </button>
            <span className="text-[11px] text-zinc-500">YouTube Data API v3</span>
          </div>

          {expandedInstructions === "youtube" && yt?.setup_instructions && (
            <div className="mt-3 p-3.5 rounded-xl bg-black/40 border border-white/[0.06] space-y-2 text-xs text-zinc-300">
              <div className="font-semibold text-zinc-200">OAuth Setup & Identity Instructions:</div>
              <ul className="list-decimal list-inside space-y-1.5 text-zinc-400 font-mono text-[11px]">
                {yt.setup_instructions.map((step, idx) => (
                  <li key={idx} className="leading-relaxed">{step}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Instagram Target */}
        <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-pink-500/20 border border-pink-500/30 flex items-center justify-center text-pink-400 font-bold text-sm">
                IG
              </div>
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <span>Instagram Reels</span>
                  {ig?.authenticated ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
                      <CheckCircleIcon className="w-3 h-3" /> Connected
                    </span>
                  ) : (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 flex items-center gap-1">
                      <AlertCircleIcon className="w-3 h-3" /> Awaiting Token
                    </span>
                  )}
                </h3>
                <p className="text-xs text-zinc-400 font-mono">
                  {ig?.account_handle || "@hitve.rse"} ({ig?.account_name || "Hitverse Reels"})
                </p>
              </div>
            </div>

            <span className="text-[10px] font-mono px-2 py-1 rounded bg-zinc-800 text-zinc-400 border border-zinc-700">
              Meta Graph API
            </span>
          </div>

          <div className="space-y-2.5 text-xs border-t border-white/[0.06] pt-4">
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Platform Handle:</span>
              <span className="font-mono text-zinc-200">@hitve.rse</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Authentication State:</span>
              <span className="font-mono text-amber-300">awaiting_graph_api_token</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Rate Limit Allocation:</span>
              <span className="font-mono text-zinc-200">25 calls / 24 hrs per user (Free)</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Financial Cost:</span>
              <span className="font-mono text-emerald-400 font-semibold">₹0.00 Free Tier</span>
            </div>
            <div className="flex items-center justify-between text-zinc-300">
              <span className="text-zinc-500">Required Permissions:</span>
              <span className="font-mono text-[10px] text-zinc-400 truncate max-w-[200px]">
                instagram_content_publish, instagram_basic
              </span>
            </div>
          </div>

          <div className="border-t border-white/[0.06] pt-3 flex items-center justify-between">
            <button
              onClick={() => setExpandedInstructions(expandedInstructions === "instagram" ? null : "instagram")}
              className="text-xs text-sky-400 hover:text-sky-300 font-medium"
            >
              {expandedInstructions === "instagram" ? "Hide Graph API Guide ▲" : "View Free Setup Guide ▼"}
            </button>
            <span className="text-[11px] text-zinc-500">Meta for Developers</span>
          </div>

          {expandedInstructions === "instagram" && ig?.setup_instructions && (
            <div className="mt-3 p-3.5 rounded-xl bg-black/40 border border-white/[0.06] space-y-2 text-xs text-zinc-300">
              <div className="font-semibold text-zinc-200">Meta Graph API Setup Steps:</div>
              <ul className="list-decimal list-inside space-y-1.5 text-zinc-400 font-mono text-[11px]">
                {ig.setup_instructions.map((step, idx) => (
                  <li key={idx} className="leading-relaxed">{step}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {/* Live Diagnostic Output Console */}
      {testResults && (
        <div className="rounded-2xl border border-sky-500/20 bg-[#0e111a] p-6 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <TerminalIcon className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-bold text-white uppercase tracking-wider">
                Live Channel Diagnostics Result
              </h3>
            </div>
            <span className="text-[11px] font-mono text-sky-400">
              Verified at {new Date(testResults.timestamp).toLocaleTimeString()}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
            <div className="p-3 rounded-xl bg-black/50 border border-white/[0.05] space-y-1.5">
              <div className="text-sky-300 font-bold">YouTube Target Check:</div>
              <div className="text-zinc-300">Status: {testResults.results?.youtube?.status}</div>
              <div className="text-zinc-300">Channel: {testResults.results?.youtube?.connected_channel?.title} ({testResults.results?.youtube?.connected_channel?.handle})</div>
              <div className="text-zinc-300">Channel ID: {testResults.results?.youtube?.connected_channel?.channel_id}</div>
              <div className="text-zinc-400 text-[11px] mt-1">{testResults.results?.youtube?.diagnostic_message}</div>
            </div>

            <div className="p-3 rounded-xl bg-black/50 border border-white/[0.05] space-y-1.5">
              <div className="text-pink-300 font-bold">Instagram Target Check:</div>
              <div className="text-zinc-300">Status: {testResults.results?.instagram?.status}</div>
              <div className="text-zinc-300">Account: {testResults.results?.instagram?.account_handle}</div>
              <div className="text-zinc-300">Rate Limit: {testResults.results?.instagram?.rate_limit_info?.user_level_rate_limit}</div>
              <div className="text-zinc-400 text-[11px] mt-1">{testResults.results?.instagram?.diagnostic_message}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
