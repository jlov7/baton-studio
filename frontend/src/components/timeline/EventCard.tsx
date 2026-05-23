"use client";

import type { EventEnvelope } from "@/lib/api/types";
import { eventDisplayLabel, eventUi } from "@/lib/events/taxonomy";
import { cn } from "@/lib/utils/cn";
import { formatDate, agentName } from "@/lib/utils/formatters";

interface EventCardProps {
  event: EventEnvelope;
  onClick?: () => void;
}

export function EventCard({ event, onClick }: EventCardProps) {
  const colors = eventUi(event.type);

  return (
    <button
      onClick={onClick}
      data-testid="event-card"
      data-event-id={event.event_id}
      className={cn(
        "focus-ring flex w-full items-start gap-3 rounded-md px-4 py-2.5 text-left transition-colors hover:bg-white/[0.04]",
        colors.bg,
      )}
    >
      {/* Timeline dot */}
      <div className="flex flex-col items-center pt-1.5 shrink-0">
        <div className={cn("w-2 h-2 rounded-full", colors.dot)} />
      </div>

      {/* Content */}
      <div className="flex flex-col gap-0.5 flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-zinc-200">
            {eventDisplayLabel(event.type)}
          </span>
          <span
            className="text-[10px] text-zinc-600 font-mono ml-auto shrink-0"
            data-release-volatile="true"
          >
            {formatDate(event.ts)}
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-zinc-500">
          <span>{agentName(event.actor.actor_id)}</span>
          {"entity_id" in event.payload && (
            <>
              <span>&middot;</span>
              <span className="font-mono truncate" data-release-volatile="true">
                {String(event.payload.entity_id)}
              </span>
            </>
          )}
          {"proposal_id" in event.payload && (
            <>
              <span>&middot;</span>
              <span className="font-mono truncate" data-release-volatile="true">
                {String(event.payload.proposal_id)}
              </span>
            </>
          )}
        </div>
      </div>
    </button>
  );
}
