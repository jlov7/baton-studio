# Repo Hygiene

`make repo-hygiene` runs deterministic public-repo hygiene checks and writes `dist/repo-hygiene.json`.

The gate checks tracked files for:

- high-signal secret patterns, including common cloud, GitHub, OpenAI, Google, Slack, and private-key formats
- local Markdown links that point outside the repo or to missing files
- GitHub Actions `uses:` entries that are missing explicit refs, are not allowlisted, or use unapproved refs

The current policy allows:

- `actions/checkout@v6`
- `actions/setup-node@v6`
- `actions/upload-artifact@v7`
- `astral-sh/setup-uv@v7`
- `pnpm/action-setup@v6`

This gate is intentionally local and reproducible. It is not a replacement for hosted secret scanning, maintainer branch protection, container image vulnerability scanning, or external security review.
