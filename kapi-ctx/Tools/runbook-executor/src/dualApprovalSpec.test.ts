import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

import {
  resetDualApprovalSpecIndex,
  resolveDualApprovalRequirement,
} from './dualApprovalSpec';

describe('resolveDualApprovalRequirement', () => {
  let repoRoot: string;
  let specDir: string;

  beforeEach(() => {
    repoRoot = mkdtempSync(path.join(tmpdir(), 'dual-approval-spec-'));
    specDir = path.join(repoRoot, 'config', 'runbooks');
    mkdirSync(specDir, { recursive: true });
    resetDualApprovalSpecIndex();
  });

  afterEach(() => {
    rmSync(repoRoot, { recursive: true, force: true });
  });

  function writeSpec(fileName: string, contents: string): void {
    writeFileSync(path.join(specDir, fileName), contents, 'utf8');
  }

  it('returns REQUIRED when the spec declares contract.dualApprovalRequired: true', () => {
    writeSpec('rb-investec-fnb-kore-chain-zar7777777-001.yaml', [
      'runbookId: RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001',
      'contract:',
      '  movesMoney: true',
      '  dualApprovalRequired: true',
      '  failClosed: true',
      '',
    ].join('\n'));
    expect(resolveDualApprovalRequirement('RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001', repoRoot))
      .toEqual({ status: 'REQUIRED' });
  });

  it('returns NOT_REQUIRED when the spec declares dualApprovalRequired: false', () => {
    writeSpec('rb-globalpi-jpm-bofa-fedwire-usd7777777-001.yaml', [
      'runbookId: RB-GLOBALPI-JPM-BOFA-FEDWIRE-USD7777777-001',
      'contract:',
      '  dualApprovalRequired: false',
      '',
    ].join('\n'));
    expect(resolveDualApprovalRequirement('RB-GLOBALPI-JPM-BOFA-FEDWIRE-USD7777777-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
  });

  it('returns NOT_REQUIRED when the spec omits the contract flag', () => {
    writeSpec('rb-plain-001.yaml', 'runbookId: RB-PLAIN-001\ncontract:\n  movesMoney: false\n');
    expect(resolveDualApprovalRequirement('RB-PLAIN-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
  });

  it('returns NOT_REQUIRED when no spec ships for the runbook', () => {
    writeSpec('rb-other-001.yaml', 'runbookId: RB-OTHER-001\ncontract:\n  dualApprovalRequired: true\n');
    expect(resolveDualApprovalRequirement('RB-UNSPECIFIED-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
  });

  it('fails closed with SPEC_UNREADABLE when a spec exists but cannot be parsed', () => {
    writeSpec('rb-broken-001.yaml', 'runbookId: RB-BROKEN-001\ncontract:\n  dualApprovalRequired: [unclosed\n');
    expect(resolveDualApprovalRequirement('RB-BROKEN-001', repoRoot).status)
      .toBe('SPEC_UNREADABLE');
  });

  it('matches the spec file case-insensitively when the runbookId field is absent', () => {
    writeSpec('RB-UPPER-CASE-SPEC-001.yaml', 'contract:\n  dualApprovalRequired: true\n');
    expect(resolveDualApprovalRequirement('RB-UPPER-CASE-SPEC-001', repoRoot))
      .toEqual({ status: 'REQUIRED' });
  });

  it('caches the index so spec files cannot change requirement mid-process', () => {
    writeSpec('rb-cached-001.yaml', 'runbookId: RB-CACHED-001\ncontract:\n  dualApprovalRequired: false\n');
    expect(resolveDualApprovalRequirement('RB-CACHED-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
    writeSpec('rb-cached-001.yaml', 'runbookId: RB-CACHED-001\ncontract:\n  dualApprovalRequired: true\n');
    expect(resolveDualApprovalRequirement('RB-CACHED-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
  });

  it('treats a missing spec directory as no shipped specs', () => {
    rmSync(specDir, { recursive: true, force: true });
    resetDualApprovalSpecIndex();
    expect(resolveDualApprovalRequirement('RB-ANYTHING-001', repoRoot))
      .toEqual({ status: 'NOT_REQUIRED' });
  });
});
