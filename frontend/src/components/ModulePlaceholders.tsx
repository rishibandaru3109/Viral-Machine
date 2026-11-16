import React from "react";

type PlaceholderProps = {
  title: string;
  icon: string;
  description: string;
  metrics: { label: string; value: string | number }[];
};

export function ModulePlaceholder({
  title,
  icon,
  description,
  metrics,
}: PlaceholderProps) {
  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-white/[0.08] bg-[#0f1016] p-8 shadow-xl">
        <div className="flex items-center gap-3 mb-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-500/10 text-xl text-violet-400">
            {icon}
          </div>
          <div>
            <h2 className="text-xl font-bold tracking-tight text-white">{title}</h2>
            <p className="text-xs text-zinc-400">{description}</p>
          </div>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-3">
          {metrics.map((m) => (
            <div
              key={m.label}
              className="rounded-xl border border-white/[0.06] bg-[#0a0b10] p-4"
            >
              <p className="text-[10px] font-bold tracking-wider text-zinc-500 uppercase">
                {m.label}
              </p>
              <p className="mt-1 text-2xl font-bold text-white">{m.value}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 rounded-xl border border-dashed border-white/[0.1] p-10 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-white/[0.02] text-xl text-zinc-500">
            {icon}
          </div>
          <h4 className="text-sm font-semibold text-zinc-300">
            {title} Module Ready
          </h4>
          <p className="mt-1 max-w-md mx-auto text-xs text-zinc-500 leading-relaxed">
            Local engine pipeline connected. Generate scripts in Content Factory to feed this module.
          </p>
        </div>
      </div>
    </div>
  );
}
