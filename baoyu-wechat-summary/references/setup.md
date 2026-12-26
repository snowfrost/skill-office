# Setup & troubleshooting — wx-cli environment

Load this file when: (a) starting a run in a fresh environment where wx-cli hasn't been verified yet, or (b) any `wx` command fails.

## Prerequisites

Use an authorized export for the selected group if available. Confirm the date range and scope before any data access. Only use an already configured, authorized read-only source. If access fails, describe the missing condition and stop. Never alter sandbox permissions, application signatures, credentials, running services or data ownership.

## wx-cli quick reference

| Command | Purpose |
|---------|---------|
| `wx --version` | Sanity-check that wx-cli is installed |
| `wx sessions --json` | List sessions only with explicit permission to disambiguate a group |
| `wx contacts --query "<name>" --json` | Fuzzy-match contacts/groups by display name, remark, or wxid |
| `wx history "<group>" --since DATE --until DATE -n N --json` | Pull a group's messages within a date range as JSON |
| `wx members "<group>" --json` | List a group's members (rarely needed; mostly for completeness) |
| `wx stats "<group>" --since DATE` | wx-cli's built-in stats; we compute our own from `wx history` JSON so the format matches our digest |

All `wx` commands accept `--json` for machine-readable output. Default output is YAML — only use it for human eyeballing during debugging.

## Troubleshooting

If permissions, provider initialization or data completeness cannot be verified, request an authorized export restricted to the selected group. Avoid repeated attempts and keep existing history unchanged. Check that the export contains stable IDs and full timestamps before incremental processing.
