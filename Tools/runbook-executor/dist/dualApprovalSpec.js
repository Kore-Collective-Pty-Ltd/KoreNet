"use strict";
// Resolves contract.dualApprovalRequired from the runbook spec YAMLs that ship
// inside the executor image (config/runbooks/*.yaml).
//
// The spec artifact is the source of truth — not a parallel list in code — so a
// runbook cannot declare maker/checker in its contract while executing under a
// single envelope, and a spec added later is honoured without a code change.
//
// Fail-closed posture:
//   spec present + contract.dualApprovalRequired === true -> REQUIRED
//   spec present but unparseable / contract unreadable    -> SPEC_UNREADABLE
//   no spec shipped for the runbook                        -> NOT_REQUIRED
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.resolveDualApprovalRequirement = resolveDualApprovalRequirement;
exports.resetDualApprovalSpecIndex = resetDualApprovalSpecIndex;
const node_fs_1 = require("node:fs");
const node_path_1 = __importDefault(require("node:path"));
const yaml_1 = require("yaml");
const indexCache = new Map();
function specIndex(specDir) {
    const cached = indexCache.get(specDir);
    if (cached)
        return cached;
    const index = { byRunbookId: new Map(), byFileName: new Map() };
    let entries = [];
    try {
        entries = (0, node_fs_1.readdirSync)(specDir).filter((name) => /\.ya?ml$/i.test(name));
    }
    catch {
        // A missing or unreadable spec directory means no spec can be resolved;
        // runbooks without a shipped spec keep their existing single-envelope gate.
        indexCache.set(specDir, index);
        return index;
    }
    for (const fileName of entries) {
        const filePath = node_path_1.default.join(specDir, fileName);
        let parsed;
        try {
            const document = (0, yaml_1.parse)((0, node_fs_1.readFileSync)(filePath, 'utf8'));
            parsed = {
                runbookId: typeof document?.runbookId === 'string' ? document.runbookId : undefined,
                required: document?.contract?.dualApprovalRequired === true,
            };
        }
        catch (error) {
            parsed = {
                parseError: `Runbook spec ${fileName} could not be parsed: ${error instanceof Error ? error.message : String(error)}`,
            };
        }
        index.byFileName.set(fileName.toLowerCase(), parsed);
        if ('runbookId' in parsed && parsed.runbookId) {
            index.byRunbookId.set(parsed.runbookId, parsed);
            index.byRunbookId.set(parsed.runbookId.toUpperCase(), parsed);
        }
    }
    indexCache.set(specDir, index);
    return index;
}
function toRequirement(spec) {
    if ('parseError' in spec) {
        return { status: 'SPEC_UNREADABLE', detail: spec.parseError };
    }
    return spec.required ? { status: 'REQUIRED' } : { status: 'NOT_REQUIRED' };
}
function resolveDualApprovalRequirement(runbookId, repoRoot = process.env['REPO_ROOT'] ?? process.cwd()) {
    const index = specIndex(node_path_1.default.join(repoRoot, 'config', 'runbooks'));
    const byId = index.byRunbookId.get(runbookId) ?? index.byRunbookId.get(runbookId.toUpperCase());
    if (byId)
        return toRequirement(byId);
    // Convention fallback: rb-<runbookId-minus-RB-prefix>.yaml, case-insensitive —
    // covers spec files that fail to parse or omit the runbookId field.
    const conventional = `rb-${runbookId.replace(/^RB-/i, '')}.yaml`.toLowerCase();
    const byFile = index.byFileName.get(conventional);
    if (byFile)
        return toRequirement(byFile);
    return { status: 'NOT_REQUIRED' };
}
// Test hook: specs are immutable per image, so the index is cached for life.
function resetDualApprovalSpecIndex() {
    indexCache.clear();
}
//# sourceMappingURL=dualApprovalSpec.js.map