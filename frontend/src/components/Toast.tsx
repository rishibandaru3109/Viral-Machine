import React from "react";
import { Toast } from "@/types/content";
import { CheckIcon, AlertCircleIcon, CloseIcon } from "./Icons";

type ToastContainerProps = {
  toasts: Toast[];
  onDismiss: (id: string) => void;
};

export function ToastContainer({ toasts, onDismiss }: ToastContainerProps) {
  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0">
      {toasts.map((toast) => {
        const isSuccess = toast.type === "success";
        const isError = toast.type === "error";
        const isWarning = toast.type === "warning";

        return (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-start gap-3 rounded-2xl border p-4 shadow-2xl backdrop-blur-md transition-all duration-300 animate-in fade-in slide-in-from-bottom-3 ${
              isSuccess
                ? "border-emerald-500/30 bg-[#0d1c16]/95 text-emerald-200"
                : isError
                ? "border-red-500/30 bg-[#1c0d0f]/95 text-red-200"
                : isWarning
                ? "border-amber-500/30 bg-[#1c160d]/95 text-amber-200"
                : "border-violet-500/30 bg-[#141021]/95 text-violet-200"
            }`}
          >
            <div className="mt-0.5 shrink-0">
              {isSuccess ? (
                <div className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400">
                  <CheckIcon className="h-3.5 w-3.5" />
                </div>
              ) : isError || isWarning ? (
                <div
                  className={`flex h-5 w-5 items-center justify-center rounded-full ${
                    isError ? "bg-red-500/20 text-red-400" : "bg-amber-500/20 text-amber-400"
                  }`}
                >
                  <AlertCircleIcon className="h-3.5 w-3.5" />
                </div>
              ) : (
                <div className="flex h-5 w-5 items-center justify-center rounded-full bg-violet-500/20 text-violet-400">
                  <span className="text-xs">ℹ</span>
                </div>
              )}
            </div>

            <div className="flex-1 min-w-0">
              <h4 className="text-xs font-semibold leading-tight text-white">{toast.title}</h4>
              {toast.message && (
                <p className="mt-0.5 text-xs text-zinc-400 leading-relaxed break-words">{toast.message}</p>
              )}
            </div>

            <button
              onClick={() => onDismiss(toast.id)}
              className="shrink-0 p-1 text-zinc-500 hover:text-zinc-200 transition-colors"
              aria-label="Dismiss notification"
            >
              <CloseIcon className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
