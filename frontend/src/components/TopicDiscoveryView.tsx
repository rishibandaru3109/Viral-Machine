"use client";

import React, { useState, useEffect, useCallback } from "react";

interface SourceLink {
  title: string;
  url: string;
  publication_date?: string;
  is_primary: boolean;
}

interface Topic {
  id: string;
  title: string;
  short_explanation: string;
  topic_category: string;
  series: string;
  audience_interest: string;
  originality_potential: string;
  visual_feasibility: string;
  commercial_relevance: string;
  source_links: SourceLink[];
  publication_date: string;
  research_confidence: number;
  heuristic_score: number;
  status: "discovered" | "approved" | "rejected" | "saved";
  created_at: string;
}

interface TopicDiscoveryViewProps {
  onSelectTopicForScript?: (topic: Topic) => void;
  showToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
}

export function TopicDiscoveryView({ onSelectTopicForScript, showToast }: TopicDiscoveryViewProps) {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [filterCategory, setFilterCategory] = useState<string>("all");
  const [filterSeries, setFilterSeries] = useState<string>("all");
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [selectedTopic, setSelectedTopic] = useState<Topic | null>(null);
  const [discovering, setDiscovering] = useState<boolean>(false);

  const fetchTopics = useCallback(async () => {
    try {
      setLoading(true);
      const res = await fetch("http://127.0.0.1:8000/api/topics/");
      if (!res.ok) throw new Error("Failed to load topics");
      const data = await res.json();
      setTopics(data.topics || []);
      if (data.topics && data.topics.length > 0 && !selectedTopic) {
        setSelectedTopic(data.topics[0]);
      }
    } catch (e: any) {
      showToast("error", "Failed to load topics", e.message);
    } finally {
      setLoading(false);
    }
  }, [showToast, selectedTopic]);

  useEffect(() => {
    fetchTopics();
  }, [fetchTopics]);

  const handleStatusChange = async (topicId: string, newStatus: string) => {
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/topics/${topicId}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus }),
      });
      if (!res.ok) throw new Error("Status update failed");
      showToast("success", "Status Updated", `Topic marked as ${newStatus}`);
      fetchTopics();
    } catch (e: any) {
      showToast("error", "Update Error", e.message);
    }
  };

  const handleDiscover = async () => {
    setDiscovering(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/topics/discover", { method: "POST" });
      const data = await res.json();
      showToast("success", "Discovery Complete", `Ingested fresh tech topics.`);
      fetchTopics();
    } catch (e: any) {
      showToast("error", "Discovery Failed", e.message);
    } finally {
      setDiscovering(false);
    }
  };

  const filtered = topics.filter((t) => {
    if (filterCategory !== "all" && t.topic_category !== filterCategory) return false;
    if (filterSeries !== "all" && t.series !== filterSeries) return false;
    if (filterStatus !== "all" && t.status !== filterStatus) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded text-xs font-semibold uppercase tracking-wider bg-primary/20 text-primary border border-primary/30">
              VIRAL MACHINE 2.0
            </span>
            <span className="text-xs text-muted-foreground">Strict ₹0 Budget Research</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight mt-1 text-foreground">
            Topic Discovery & Research Workspace
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Technology explained through money, engineering, failures, and business decisions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleDiscover}
            disabled={discovering}
            className="px-4 py-2 bg-primary/20 hover:bg-primary/30 border border-primary/40 text-primary rounded-lg text-sm font-semibold flex items-center gap-2 transition-all disabled:opacity-50"
          >
            <span>{discovering ? "Querying Tech Feeds..." : "⚡ Ingest Live Tech Topics"}</span>
          </button>
        </div>
      </div>

      {/* Filters Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3 bg-card border border-border rounded-xl">
        <div>
          <label className="block text-xs font-medium text-muted-foreground mb-1">Category</label>
          <select
            value={filterCategory}
            onChange={(e) => setFilterCategory(e.target.value)}
            className="w-full bg-secondary border border-border text-foreground rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <option value="all">All Categories (6)</option>
            <option value="hardware_infra">Hardware & AI Infra</option>
            <option value="saas_economics">Software & SaaS Economics</option>
            <option value="cybersecurity_failures">Cybersecurity Failures</option>
            <option value="programming">Programming & Compilers</option>
            <option value="ai_tools">AI Tools & Applied Intelligence</option>
            <option value="business_case_studies">Business Case Studies</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-muted-foreground mb-1">Series</label>
          <select
            value={filterSeries}
            onChange={(e) => setFilterSeries(e.target.value)}
            className="w-full bg-secondary border border-border text-foreground rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <option value="all">All Series (3)</option>
            <option value="THE HIDDEN COST">THE HIDDEN COST</option>
            <option value="ENGINEERING DISASTERS">ENGINEERING DISASTERS</option>
            <option value="UNDER THE HOOD">UNDER THE HOOD</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-muted-foreground mb-1">Status</label>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="w-full bg-secondary border border-border text-foreground rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <option value="all">All Statuses</option>
            <option value="approved">Approved for Production</option>
            <option value="discovered">Discovered (Pending)</option>
            <option value="saved">Saved for Later</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      {/* Main Grid: List on Left, Detail Dossier on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Topic Cards */}
        <div className="lg:col-span-5 space-y-3 overflow-y-auto max-h-[750px] pr-1">
          {loading ? (
            <div className="p-8 text-center text-sm text-muted-foreground">Loading researched topics...</div>
          ) : filtered.length === 0 ? (
            <div className="p-8 text-center text-sm text-muted-foreground">No topics match the selected filters.</div>
          ) : (
            filtered.map((topic) => {
              const isSelected = selectedTopic?.id === topic.id;
              return (
                <div
                  key={topic.id}
                  onClick={() => setSelectedTopic(topic)}
                  className={`p-4 rounded-xl border cursor-pointer transition-all ${
                    isSelected
                      ? "bg-secondary/80 border-primary shadow-sm"
                      : "bg-card hover:bg-secondary/40 border-border"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-primary">
                      {topic.series}
                    </span>
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-semibold capitalize ${
                        topic.status === "approved"
                          ? "bg-green-500/20 text-green-400 border border-green-500/30"
                          : topic.status === "rejected"
                          ? "bg-red-500/20 text-red-400 border border-red-500/30"
                          : topic.status === "saved"
                          ? "bg-yellow-500/20 text-yellow-400 border border-yellow-500/30"
                          : "bg-muted text-muted-foreground"
                      }`}
                    >
                      {topic.status}
                    </span>
                  </div>

                  <h3 className="text-sm font-semibold text-foreground line-clamp-2">{topic.title}</h3>
                  <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{topic.short_explanation}</p>

                  <div className="flex items-center justify-between mt-3 pt-2 border-t border-border/50 text-[11px] text-muted-foreground">
                    <span>{topic.source_links.length} Primary Source(s)</span>
                    <span className="font-mono font-semibold text-primary">
                      Score: {topic.heuristic_score}/100
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Right Column: Detailed Topic Dossier */}
        <div className="lg:col-span-7">
          {selectedTopic ? (
            <div className="bg-card border border-border rounded-xl p-6 space-y-6">
              {/* Header */}
              <div>
                <div className="flex items-center justify-between gap-3">
                  <span className="px-2.5 py-1 rounded text-xs font-bold uppercase tracking-wider bg-primary/20 text-primary border border-primary/30">
                    {selectedTopic.series}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleStatusChange(selectedTopic.id, "approved")}
                      className={`px-3 py-1 text-xs font-semibold rounded-lg border transition-all ${
                        selectedTopic.status === "approved"
                          ? "bg-green-500 text-black border-green-500"
                          : "bg-green-500/20 text-green-400 border-green-500/40 hover:bg-green-500/30"
                      }`}
                    >
                      ✓ Approve
                    </button>
                    <button
                      onClick={() => handleStatusChange(selectedTopic.id, "saved")}
                      className="px-3 py-1 text-xs font-semibold rounded-lg bg-yellow-500/20 text-yellow-400 border border-yellow-500/40 hover:bg-yellow-500/30"
                    >
                      Save Later
                    </button>
                    <button
                      onClick={() => handleStatusChange(selectedTopic.id, "rejected")}
                      className="px-3 py-1 text-xs font-semibold rounded-lg bg-red-500/20 text-red-400 border border-red-500/40 hover:bg-red-500/30"
                    >
                      Reject
                    </button>
                  </div>
                </div>

                <h2 className="text-xl font-bold text-foreground mt-3">{selectedTopic.title}</h2>
                <p className="text-sm text-muted-foreground mt-2">{selectedTopic.short_explanation}</p>
              </div>

              {/* Research Metrics & Angles */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 bg-secondary/60 rounded-lg border border-border">
                  <div className="text-[10px] uppercase font-semibold text-muted-foreground">Originality</div>
                  <div className="text-sm font-bold text-foreground mt-0.5">{selectedTopic.originality_potential}</div>
                </div>
                <div className="p-3 bg-secondary/60 rounded-lg border border-border">
                  <div className="text-[10px] uppercase font-semibold text-muted-foreground">Visual Feasibility</div>
                  <div className="text-sm font-bold text-foreground mt-0.5">{selectedTopic.visual_feasibility}</div>
                </div>
                <div className="p-3 bg-secondary/60 rounded-lg border border-border">
                  <div className="text-[10px] uppercase font-semibold text-muted-foreground">Commercial Value</div>
                  <div className="text-sm font-bold text-foreground mt-0.5">{selectedTopic.commercial_relevance}</div>
                </div>
                <div className="p-3 bg-secondary/60 rounded-lg border border-border">
                  <div className="text-[10px] uppercase font-semibold text-muted-foreground">Confidence</div>
                  <div className="text-sm font-bold text-primary mt-0.5">
                    {Math.round(selectedTopic.research_confidence * 100)}%
                  </div>
                </div>
              </div>

              {/* Viewer Hook Angle */}
              <div className="p-4 bg-secondary/40 rounded-xl border border-border/80">
                <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  Viewer Interest & Hook Angle
                </h4>
                <p className="text-sm text-foreground mt-1.5">{selectedTopic.audience_interest}</p>
              </div>

              {/* Primary Source Citations */}
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground mb-3 flex items-center justify-between">
                  <span>Verified Primary Sources & Evidence ({selectedTopic.source_links.length})</span>
                  <span className="text-[10px] text-green-400">Strict Factual Policy Enforced</span>
                </h4>
                <div className="space-y-2.5">
                  {selectedTopic.source_links.map((link, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-lg bg-secondary/50 border border-border flex items-start justify-between gap-3"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-foreground">{link.title}</span>
                          {link.is_primary && (
                            <span className="text-[9px] px-1.5 py-0.2 bg-primary/20 text-primary border border-primary/30 rounded font-mono">
                              PRIMARY
                            </span>
                          )}
                        </div>
                        <a
                          href={link.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-xs text-primary hover:underline font-mono break-all inline-block"
                        >
                          {link.url}
                        </a>
                      </div>
                      {link.publication_date && (
                        <span className="text-[10px] font-mono text-muted-foreground shrink-0">
                          {link.publication_date}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="p-12 text-center text-sm text-muted-foreground bg-card border border-border rounded-xl">
              Select a topic on the left to inspect research sources and approval status.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
