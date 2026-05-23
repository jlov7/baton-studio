"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Pause, Play } from "@phosphor-icons/react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { EmptyState } from "@/components/shared/EmptyState";
import { useMissionContext } from "@/lib/state/MissionContext";
import { useInspector } from "@/components/layout/InspectorDrawer";
import { EventStream } from "@/components/timeline/EventStream";
import { FilterBar } from "@/components/timeline/FilterBar";
import { MonoText } from "@/components/shared/MonoText";
import { Badge } from "@/components/shared/Badge";
import { formatDate, agentName } from "@/lib/utils/formatters";
import type { EventEnvelope } from "@/lib/api/types";

export default function TimelinePage() {
  const { mission, events } = useMissionContext();
  const { openInspector, closeInspector } = useInspector();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [filter, setFilter] = useState("all");
  const [replayIndex, setReplayIndex] = useState(Number.MAX_SAFE_INTEGER);
  const [isPlaying, setIsPlaying] = useState(false);

  const filteredEvents = useMemo(() => {
    if (filter === "all") return events;
    return events.filter((e) => e.type.startsWith(filter));
  }, [events, filter]);

  const replayPosition = Math.min(replayIndex, filteredEvents.length);
  const playbackActive = isPlaying && replayPosition < filteredEvents.length;
  const visibleEvents = filteredEvents.slice(0, replayPosition);
  const handleFilterChange = useCallback((nextFilter: string) => {
    setFilter(nextFilter);
    setReplayIndex(Number.MAX_SAFE_INTEGER);
    setIsPlaying(false);
  }, []);

  const openEventInspector = useCallback(
    (event: EventEnvelope) => {
      openInspector(
        event.type,
        <div className="flex flex-col gap-3">
          <MonoText>{event.event_id}</MonoText>
          <div className="flex items-center gap-2">
            <Badge variant="amber">{event.type}</Badge>
            <span className="text-xs text-zinc-500">{formatDate(event.ts)}</span>
          </div>
          <div>
            <h4 className="text-xs text-zinc-500 uppercase tracking-wider mb-1">
              Actor
            </h4>
            <p className="text-sm text-zinc-300">
              {event.actor.display_name || agentName(event.actor.actor_id)}{" "}
              <span className="text-zinc-500">({event.actor.actor_type})</span>
            </p>
          </div>
          <div>
            <h4 className="text-xs text-zinc-500 uppercase tracking-wider mb-1">
              Payload
            </h4>
            <pre className="text-xs font-mono text-zinc-400 bg-zinc-900/80 rounded-lg p-3 border border-white/[0.06] overflow-x-auto">
              {JSON.stringify(event.payload, null, 2)}
            </pre>
          </div>
        </div>,
      );
    },
    [openInspector],
  );

  const handleEventClick = useCallback(
    (event: EventEnvelope) => {
      openEventInspector(event);
      const params = new URLSearchParams(searchParams.toString());
      params.set("event", event.event_id);
      router.push(`${pathname}?${params.toString()}`);
    },
    [openEventInspector, pathname, router, searchParams],
  );

  useEffect(() => {
    const eventId = searchParams.get("event");
    if (!eventId) {
      closeInspector();
      return;
    }
    const event = events.find((item) => item.event_id === eventId);
    if (event) {
      openEventInspector(event);
    }
  }, [closeInspector, events, openEventInspector, searchParams]);

  useEffect(() => {
    if (!playbackActive) return;

    const timeout = window.setTimeout(() => {
      setReplayIndex((current) => Math.min(current + 1, filteredEvents.length));
    }, 350);
    return () => window.clearTimeout(timeout);
  }, [filteredEvents.length, playbackActive]);

  const handlePlaybackToggle = useCallback(() => {
    if (playbackActive) {
      setIsPlaying(false);
      return;
    }
    if (filteredEvents.length === 0) return;
    setReplayIndex((current) => (current >= filteredEvents.length ? 0 : current));
    setIsPlaying(true);
  }, [filteredEvents.length, playbackActive]);

  if (!mission) {
    return (
      <EmptyState
        title="No Mission Loaded"
        description="Load a mission from Mission Control to view the event timeline."
      />
    );
  }

  if (events.length === 0) {
    return (
      <EmptyState
        title="No Events Yet"
        description="Load a demo mission or import a mission pack to view the event stream."
      />
    );
  }

  return (
    <>
      <h1 className="sr-only">Timeline</h1>
      <div className="flex flex-col h-full">
        <FilterBar
          activeFilter={filter}
          onFilterChange={handleFilterChange}
          eventCount={visibleEvents.length}
        />
        <div className="flex items-center gap-3 border-b border-white/[0.08] bg-[#0b0d10]/70 px-4 py-2">
          <span className="text-[11px] font-semibold uppercase text-zinc-500">Replay</span>
          <button
            type="button"
            onClick={handlePlaybackToggle}
            aria-label={playbackActive ? "Pause replay" : "Play replay"}
            className="focus-ring inline-flex h-7 w-7 items-center justify-center rounded-md border border-white/[0.08] bg-zinc-950 text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100"
          >
            {playbackActive ? (
              <Pause size={13} weight="fill" />
            ) : (
              <Play size={13} weight="fill" />
            )}
          </button>
          <input
            aria-label="Replay position"
            type="range"
            min={0}
            max={filteredEvents.length}
            value={replayPosition}
            onChange={(event) => setReplayIndex(Number(event.target.value))}
            className="h-1 flex-1 accent-cyan-300"
          />
          <span
            className="w-20 text-right font-mono text-[11px] text-zinc-500"
            data-testid="timeline-replay-counter"
          >
            {replayPosition}/{filteredEvents.length}
          </span>
        </div>
        <EventStream events={visibleEvents} onEventClick={handleEventClick} />
      </div>
    </>
  );
}
