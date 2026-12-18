import { execRunbook } from './exec-common';
import { readFileSync } from 'fs';
const envelope = JSON.parse(readFileSync('C:/Users/BRYANM~1/AppData/Local/Temp/exr2-live-envelope.json', 'utf8').replace(/^\uFEFF/, ''));
execRunbook('RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
  { container: 'mcp-runbook-executor', deployment: 'mcp-runbook-executor', namespace: 'korenet-copilot',
    image: 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c3f88fedce4741b8ff29f0bd48eca020e79ccc8abbbe8340bf0e6f02aa6ac81e', dryRun: false },
  envelope, 'CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03')
  .catch(e => { console.error('ERR', e?.message ?? e); process.exit(1); });
