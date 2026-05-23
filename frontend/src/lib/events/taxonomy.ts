import taxonomy from "./event_taxonomy.json";

interface EventUiSpec {
  dot: string;
  bg: string;
}

interface EventSpec {
  label: string;
  domain: string;
  description: string;
  ui: EventUiSpec;
}

const events = taxonomy.events as Record<string, EventSpec>;

export const eventTaxonomyVersion = taxonomy.schema_version;
export const eventTypes = Object.keys(events).sort();

export function eventSpec(type: string): EventSpec | undefined {
  return events[type];
}

export function eventDisplayLabel(type: string): string {
  return eventSpec(type)?.label ?? type.replace(/[._]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function eventUi(type: string): EventUiSpec {
  return eventSpec(type)?.ui ?? { dot: "bg-zinc-500", bg: "" };
}
