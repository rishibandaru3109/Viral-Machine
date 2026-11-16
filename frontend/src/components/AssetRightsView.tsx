"use client";

import React, { useState, useEffect, useCallback } from "react";

interface AssetRightsRecord {
  asset_id: string;
  asset_name: string;
  asset_type: string;
  source_url: string;
  creator: string;
  license_type: string;
  date_acquired: string;
  commercial_use_permitted: boolean;
  attribution_required: boolean;
  attribution_text?: string;
  modification_permitted: boolean;
  restrictions?: string;
  local_file_path: string;
  verification_status: "verified" | "pending" | "rejected" | "revoked";
  verified_by: string;
  notes?: string;
}

interface AssetRightsViewProps {
  showToast: (type: "success" | "error" | "info" | "warning", title: string, message?: string) => void;
}

export function AssetRightsView({ showToast }: AssetRightsViewProps) {
  const [assets, setAssets] = useState<AssetRightsRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  const fetchAssets = useCallback(async () => {
    try {
      setLoading(true);
      const res = await fetch("http://127.0.0.1:8000/api/rights");
      if (!res.ok) throw new Error("Failed to load asset rights registry");
      const data = await res.json();
      setAssets(data.assets || []);
    } catch (e: any) {
      showToast("error", "Failed to load registry", e.message);
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchAssets();
  }, [fetchAssets]);

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded text-xs font-semibold uppercase tracking-wider bg-primary/20 text-primary border border-primary/30">
              PHASE SEVEN: RIGHTS ENGINE
            </span>
            <span className="text-xs text-muted-foreground">Zero Unauthorized Copyright Policy</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight mt-1 text-foreground">
            Asset Rights & Commercial License Registry
          </h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Every audio, video, footage, and font asset must have explicit commercial clearance before entering assembly.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="px-3 py-1.5 rounded-lg bg-green-500/10 border border-green-500/30 text-green-400 text-xs font-semibold">
            ✓ Hard Gate Active: Unverified Assets Blocked
          </div>
        </div>
      </div>

      {/* Asset List Table */}
      <div className="bg-card border border-border rounded-xl overflow-hidden">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <h3 className="text-sm font-semibold text-foreground">
            Registered Production Assets ({assets.length})
          </h3>
          <span className="text-xs text-muted-foreground font-mono">storage/asset_rights.json</span>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-muted-foreground">Loading asset registry...</div>
        ) : assets.length === 0 ? (
          <div className="p-8 text-center text-sm text-muted-foreground">No registered assets found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-secondary/60 text-muted-foreground uppercase text-[10px] tracking-wider border-b border-border">
                <tr>
                  <th className="p-3.5">Asset Name & Type</th>
                  <th className="p-3.5">Creator & Source</th>
                  <th className="p-3.5">License</th>
                  <th className="p-3.5">Commercial Use</th>
                  <th className="p-3.5">Verification</th>
                  <th className="p-3.5">Storage Path</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50 text-foreground">
                {assets.map((asset) => (
                  <tr key={asset.asset_id} className="hover:bg-secondary/30 transition-colors">
                    <td className="p-3.5">
                      <div className="font-semibold text-foreground">{asset.asset_name}</div>
                      <span className="text-[10px] uppercase font-mono text-primary">{asset.asset_type}</span>
                    </td>
                    <td className="p-3.5">
                      <div className="font-medium">{asset.creator}</div>
                      <div className="text-[11px] text-muted-foreground font-mono truncate max-w-[200px]">
                        {asset.source_url}
                      </div>
                    </td>
                    <td className="p-3.5">
                      <span className="px-2 py-0.5 rounded bg-secondary border border-border text-[11px] font-medium">
                        {asset.license_type}
                      </span>
                    </td>
                    <td className="p-3.5">
                      {asset.commercial_use_permitted ? (
                        <span className="px-2 py-0.5 rounded bg-green-500/20 text-green-400 border border-green-500/30 text-[10px] font-semibold">
                          CLEARED (₹0)
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-red-500/20 text-red-400 border border-red-500/30 text-[10px] font-semibold">
                          FORBIDDEN
                        </span>
                      )}
                    </td>
                    <td className="p-3.5">
                      <div className="flex items-center gap-1.5">
                        <span className="w-2 h-2 rounded-full bg-green-400"></span>
                        <span className="capitalize font-semibold text-green-400">{asset.verification_status}</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground mt-0.5">{asset.verified_by}</div>
                    </td>
                    <td className="p-3.5 font-mono text-[11px] text-muted-foreground">
                      {asset.local_file_path}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
