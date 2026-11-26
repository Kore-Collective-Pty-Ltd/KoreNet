#!/usr/bin/env node
/**
 * Runbook scaffolder (#49) — generates a governance-consistent runbook markdown
 * file under `docs/runbooks/` from a single template, so operational docs stay
 * uniform (When to use / Preconditions / Procedure / Fail-closed) and never
 * drift from the control-plane doctrine.
 *
 * Usage:
 *   npm run scaffold:runbook -- --slug rotate-lick-key --title "Rotate a LICK signing key" --gated
 *   npm run scaffold:runbook -- --slug capacity-check --title "Check fleet capacity"
 *
 * Flags:
 *   --slug   kebab-case file name (required)          -> docs/runbooks/<slug>.md
 *   --title  human title (required)
 *   --gated  mark the runbook as a gated (privileged) action (optional)
 *   --force  overwrite an existing file (optional; refuses by default)
 *
 * The script is intentionally dependency-free (Node stdlib only) so it runs on
 * any self-hosted runner without an install step.
 */

import { existsSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

interface Args {
  slug?: string;
  title?: string;
  gated: boolean;
  force: boolean;
}

function parseArgs(argv: readonly string[]): Args {
  const args: Args = { gated: false, force: false };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--gated") args.gated = true;
    else if (a === "--force") args.force = true;
    else if (a === "--slug") {
      const v = argv[i + 1];
      if (v !== undefined) {
        args.slug = v;
        i += 1;
      }
    } else if (a === "--title") {
      const v = argv[i + 1];
      if (v !== undefined) {
        args.title = v;
        i += 1;
      }
    }
  }
  return args;
}

const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function template(title: string, gated: boolean): string {
  const gateBanner = gated
    ? "**Gated.** This is a privileged action — authority-checked, " +
      "correlation-stamped, idempotent where applicable, and audited.\n"
    : "**Read-only.** This runbook performs no state changes.\n";

  const failClosed = gated
    ? `## Fail-closed

- Missing/insufficient authority → \`GOVERNANCE_VIOLATION\`, nothing changes.
- Any failure is published as an error event on the mapped topic — never
  silently dropped.
- State changes require a LICK seal + confirmation phrase + PNR preflight; if
  any is absent, the request is denied fail-closed.
`
    : `## Fail-closed

- This runbook only reads. If a data source is unavailable, report the outage
  (error event) and stop — do not infer or fabricate values.
`;

  return `# Runbook: ${title}

${gateBanner}
## When to use

- TODO: describe the trigger / symptom that calls for this runbook.

## Preconditions

- TODO: what must be true before starting (root cause fixed, authority held, …).
${gated ? "- The caller holds the required authority for this action.\n" : ""}
## Procedure

1. TODO: step one (include the exact command / MCP call + correlationId).
2. TODO: step two.
3. TODO: verification — how to confirm success.

${failClosed}
## Governance invariants (never bypass)

- \`correlationId\` on every request/response; \`causationId\` on caused messages.
- Reads via postgres-mcp only; writes via fabric-proxy-mcp only, LICK-signed.
- \`getAgentStatus\` before \`routeToAgent\`; never route to a non-\`healthy\` agent.
`;
}

function main(): void {
  const args = parseArgs(process.argv.slice(2));

  if (!args.slug || !args.title) {
    console.error(
      "usage: scaffold-runbook --slug <kebab-case> --title <title> [--gated] [--force]",
    );
    process.exit(2);
  }
  if (!SLUG_RE.test(args.slug)) {
    console.error(`invalid --slug '${args.slug}': must be kebab-case`);
    process.exit(2);
  }

  const runbooksDir = resolve(__dirname, "..", "docs", "runbooks");
  const outPath = join(runbooksDir, `${args.slug}.md`);

  if (existsSync(outPath) && !args.force) {
    console.error(`refusing to overwrite existing ${outPath} (pass --force)`);
    process.exit(1);
  }

  writeFileSync(outPath, template(args.title, args.gated), "utf8");
  console.log(`created ${outPath}`);
  console.log(
    "next: fill in the TODOs, then add a row to docs/runbooks/README.md",
  );
}

main();
