// Copies the sovereign Benjii Prime persona markdown from the repo's
// .github/agents/ into the app's config/ folder so it ships inside the packaged
// asar (config/** is in electron-builder's files). The runtime loader reads the
// dev repo path first and falls back to this bundled copy in the installed app.
//
// The canonical .github manifest declares tools as a flat YAML list of
// 'server/*' patterns plus VS Code built-in names, which
// electron/agent/benjii-persona.ts parseToolBindings cannot read (it only
// understands the structured `- mcp:` / `- type: vscode` + `tool:` schema).
// This script therefore rewrites the frontmatter tools block into that
// structured schema while carrying the canonical body (incl. the owner-set
// governance section) through verbatim.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const appDir = path.resolve(scriptDir, '..');
const repoRoot = path.resolve(appDir, '..', '..');
const src = path.join(repoRoot, '.github', 'agents', 'benjii-prime.agent.md');
const destDir = path.join(appDir, 'config');
const dest = path.join(destDir, 'benjii-prime.agent.md');

// VS Code built-in tool names in the canonical flat list (plus the literal
// 'vscode' marker, which is the type, not a tool).
const VSCODE_HOST_TOOLS = new Set([
  'execute', 'read', 'agent', 'edit', 'search', 'web', 'browser', 'todo',
]);

/**
 * Converts a canonical .github agent manifest into the bundled format the
 * orchestrator parser consumes: structured tools frontmatter + verbatim body.
 * Returns the source unchanged if it already uses the structured schema or has
 * no parseable flat tools list.
 */
export function toBundledPersona(raw) {
  const fmMatch = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/);
  if (!fmMatch) return raw;
  const fm = fmMatch[1];
  const body = fmMatch[2];
  if (!/^tools:\s*\[/m.test(fm)) return raw; // already structured / no flat list

  const lines = fm.split(/\r?\n/);
  const out = [];
  let i = 0;
  // Copy frontmatter verbatim up to (but excluding) the tools: line.
  while (i < lines.length && !/^tools:\s*\[/.test(lines[i])) {
    // Stop the scalar copy at tools: — but keep any lines before it.
    out.push(lines[i]);
    i++;
  }
  // Find the end of the (possibly multi-line) tools: [...] statement.
  let j = i;
  while (j < lines.length && !/^\s*\]/.test(lines[j]) && !/\],?\s*$/.test(lines[j])) j++;
  if (j < lines.length) j++; // consume closing line of the flow list if present
  const toolsSource = lines.slice(i, j).join('\n');
  const items = (toolsSource.match(/'[^']*'/g) || []).map((s) => s.slice(1, -1));
  if (items.length === 0) return raw;

  out.push('tools:');
  for (const it of items) {
    if (it.endsWith('/*')) {
      out.push(`  # -- ${it.slice(0, -2)} (all tools) --`);
      out.push(`  - mcp: ${it.slice(0, -2)}`);
    } else if (VSCODE_HOST_TOOLS.has(it)) {
      out.push('  # -- vscode host tool --');
      out.push('  - type: vscode');
      out.push(`    tool: ${it}`);
    }
    // literal 'vscode' and unknown bare names are type markers / not tools — skip
  }
  // Append any frontmatter lines after the tools block (none expected today).
  out.push(...lines.slice(j));

  return `---\n${out.join('\n')}\n---\n${body}`;
}

if (fs.existsSync(src)) {
  fs.mkdirSync(destDir, { recursive: true });
  const bundled = toBundledPersona(fs.readFileSync(src, 'utf8'));
  fs.writeFileSync(dest, bundled);
  console.log(`bundled persona -> config/benjii-prime.agent.md (${fs.statSync(dest).size} bytes)`);
} else if (fs.existsSync(dest)) {
  console.log('persona source not found in repo; keeping existing bundled config/benjii-prime.agent.md');
} else {
  console.warn('WARNING: no persona source and no bundled copy; app will fall back to the built-in default persona');
}
