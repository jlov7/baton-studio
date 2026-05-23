"use client";

import type { ReactNode } from "react";
import { CircleNotch, WarningCircle } from "@phosphor-icons/react";
import { NavRail } from "./NavRail";
import { TopHUD } from "./TopHUD";
import { InspectorDrawer, useInspector } from "./InspectorDrawer";
import { useKeyboardShortcuts } from "@/lib/hooks/useKeyboard";
import { useMissionContext } from "@/lib/state/MissionContext";

export function AppShell({ children }: { children: ReactNode }) {
  const { open, title, content, closeInspector } = useInspector();
  const { missionId, loading, error, errorStatus, refresh } = useMissionContext();
  useKeyboardShortcuts();

  return (
    <div className="app-grid flex h-screen overflow-hidden bg-[#090a0c] text-zinc-100">
      <NavRail />
      <div className="flex flex-col flex-1 min-w-0">
        <TopHUD />
        <MissionStatusBanner
          missionId={missionId}
          loading={loading}
          error={error}
          errorStatus={errorStatus}
          onRetry={refresh}
        />
        <div className="flex flex-1 min-h-0 pb-16 md:pb-0">
          <main className="flex-1 overflow-y-auto">{children}</main>
          <InspectorDrawer open={open} title={title} onClose={closeInspector}>
            {content}
          </InspectorDrawer>
        </div>
      </div>
    </div>
  );
}

function MissionStatusBanner({
  missionId,
  loading,
  error,
  errorStatus,
  onRetry,
}: {
  missionId: string | null;
  loading: boolean;
  error: string | null;
  errorStatus: number | null;
  onRetry: () => Promise<void>;
}) {
  if (loading && missionId) {
    return (
      <div
        role="status"
        className="flex min-h-10 items-center gap-2 border-b border-cyan-400/15 bg-cyan-400/[0.07] px-3 text-xs text-cyan-100 md:px-5"
      >
        <CircleNotch size={15} className="animate-spin text-cyan-300" />
        <span className="font-medium">Loading mission state...</span>
      </div>
    );
  }

  if (!error) return null;

  const isAuth = errorStatus === 401 || errorStatus === 403;
  const isStale = errorStatus === 404;
  const title = isAuth
    ? "Authentication required"
    : isStale
      ? "Saved mission cleared"
      : "Mission load failed";
  const canRetry = missionId && !isStale;

  return (
    <div
      role="status"
      className="flex min-h-10 flex-wrap items-center gap-2 border-b border-amber-400/15 bg-amber-400/[0.08] px-3 py-2 text-xs text-amber-100 md:px-5"
    >
      <WarningCircle size={15} weight="duotone" className="shrink-0 text-amber-300" />
      <span className="font-semibold">{title}</span>
      <span className="min-w-0 flex-1 text-amber-200/75">{error}</span>
      {canRetry && (
        <button
          type="button"
          onClick={() => void onRetry()}
          className="focus-ring rounded-md border border-amber-300/20 px-2 py-1 font-medium text-amber-100 transition-colors hover:bg-amber-300/10"
        >
          Retry mission load
        </button>
      )}
    </div>
  );
}
