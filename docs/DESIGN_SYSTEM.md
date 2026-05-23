# Design System

Baton Studio uses a compact control-room system, not a marketing surface. The rules below are the source of truth for visual changes and test expectations.

## Tokens

| Token | Use |
| --- | --- |
| `#090a0c` | App background and modal substrate |
| `#0b0d10` | Primary panel/canvas surface |
| `zinc-950..zinc-300` | Text, borders, dividers, and inactive controls |
| `cyan` | Active mission energy, selected graph/timeline controls, primary action |
| `amber` | Baton ownership, warnings, and recoverable operational state |
| `emerald` | Healthy/connected/success state |
| `red` | Stale, rejected, failed, or destructive state |

State colors are semantic. Do not introduce decorative gradients or one-off hues unless a new product state has been named in docs and tests.

## Spacing And Shape

- Primary page padding: `p-4 md:p-6`.
- Dense toolbar padding: `px-4 py-2`.
- Panel radius: `rounded-lg` or smaller; nested cards are avoided.
- Icon buttons should be square and stable: `h-7 w-7` or `h-8 w-8`.
- Data canvases must keep explicit height through parent layout, not content growth.

## Type

- Product labels use small uppercase text with neutral zinc color.
- IDs, timestamps, counts, event payloads, and schema fragments use `font-mono`.
- No viewport-scaled type. No negative letter spacing.

## Component States

Every interactive control needs visible default, hover, focus, active, disabled, and loading states. Current mandatory state surfaces:

- Empty mission/world/graph/timeline states with next action or recovery text.
- Backend loading and offline states before the app shell mounts.
- Mission loading, stale mission, unauthorized production, and generic mission-load errors in the app shell status banner.
- Timeline replay paused/resumed/scrubbed/filtered states.
- Graph search/lens zero-match state and machine-readable node/edge counts.

## Motion

Motion is state explanation only. Acceptable motion:

- Loading spinner in the mission status banner.
- Graph fit/focus and invalidation edge treatment.
- Timeline replay progression.

Release screenshots, quality tests, and reduced-motion users must receive deterministic non-essential motion.

## Verification

Frontend changes that affect rendered behavior should pass:

- `pnpm --dir frontend lint`
- `pnpm --dir frontend typecheck`
- `make e2e`
- `make frontend-quality`
- `make release-artifacts` when screenshots or diagrams are affected

Visual claims require a deterministic screenshot or browser assertion, not prose.
