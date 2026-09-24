/**
 * Unit tests for the GitHub webhook helpers.
 *
 * Pure helpers; no HTTP, no Service Bus, no network.
 */

import { createHmac } from 'node:crypto';

import {
  ALLOWED_EVENTS,
  buildBusEnvelope,
  extractGitHubHeaders,
  isAllowedEvent,
  verifyGitHubSignature,
} from './webhook';

// ---------------------------------------------------------------------------
// Header extraction
// ---------------------------------------------------------------------------

describe('extractGitHubHeaders', () => {
  it('extracts required headers from a lowercased express-style request', () => {
    const h = extractGitHubHeaders({
      'x-github-event': 'pull_request',
      'x-github-delivery': '11111111-1111-1111-1111-111111111111',
      'x-hub-signature-256': 'sha256=' + 'a'.repeat(64),
      'x-github-hook-id': '4242',
    });
    expect(h).not.toBeNull();
    expect(h!.event).toBe('pull_request');
    expect(h!.deliveryId).toBe('11111111-1111-1111-1111-111111111111');
    expect(h!.signature.startsWith('sha256=')).toBe(true);
    expect(h!.hookId).toBe('4242');
  });

  it('returns null when any required header is missing', () => {
    expect(
      extractGitHubHeaders({
        'x-github-delivery': 'd',
        'x-hub-signature-256': 'sha256=' + 'a'.repeat(64),
      })
    ).toBeNull();
    expect(
      extractGitHubHeaders({
        'x-github-event': 'push',
        'x-hub-signature-256': 'sha256=' + 'a'.repeat(64),
      })
    ).toBeNull();
    expect(
      extractGitHubHeaders({
        'x-github-event': 'push',
        'x-github-delivery': 'd',
      })
    ).toBeNull();
  });

  it('handles array-valued headers (first element)', () => {
    const h = extractGitHubHeaders({
      'x-github-event': ['push'],
      'x-github-delivery': ['d'],
      'x-hub-signature-256': ['sha256=' + 'a'.repeat(64)],
    });
    expect(h?.event).toBe('push');
    expect(h?.deliveryId).toBe('d');
  });

  it('returns null on empty / undefined input', () => {
    expect(extractGitHubHeaders(undefined)).toBeNull();
    expect(extractGitHubHeaders({})).toBeNull();
  });
});

// ---------------------------------------------------------------------------
// Signature verification
// ---------------------------------------------------------------------------

const SECRET = 'a-test-webhook-secret-min-16-chars';

function sign(body: string | Buffer, secret = SECRET): string {
  const buf = typeof body === 'string' ? Buffer.from(body, 'utf8') : body;
  return 'sha256=' + createHmac('sha256', secret).update(buf).digest('hex');
}

describe('verifyGitHubSignature', () => {
  it('accepts a valid signature over the raw body', () => {
    const body = JSON.stringify({ action: 'opened', number: 1 });
    const sig = sign(body);
    expect(verifyGitHubSignature(sig, body, SECRET)).toBe(true);
    expect(verifyGitHubSignature(sig, Buffer.from(body, 'utf8'), SECRET)).toBe(true);
  });

  it('rejects when the body is mutated by even one byte', () => {
    const body = JSON.stringify({ action: 'opened' });
    const sig = sign(body);
    const tampered = body.replace('opened', 'closed');
    expect(verifyGitHubSignature(sig, tampered, SECRET)).toBe(false);
  });

  it('rejects when the secret is wrong', () => {
    const body = JSON.stringify({ action: 'opened' });
    const sig = sign(body, 'wrong-secret');
    expect(verifyGitHubSignature(sig, body, SECRET)).toBe(false);
  });

  it('rejects malformed signature headers', () => {
    const body = 'x';
    // Missing prefix.
    expect(verifyGitHubSignature('a'.repeat(64), body, SECRET)).toBe(false);
    // Wrong prefix.
    expect(verifyGitHubSignature('sha1=' + 'a'.repeat(40), body, SECRET)).toBe(false);
    // Wrong-length digest.
    expect(verifyGitHubSignature('sha256=' + 'a'.repeat(63), body, SECRET)).toBe(false);
    expect(verifyGitHubSignature('sha256=' + 'a'.repeat(65), body, SECRET)).toBe(false);
    // Empty string.
    expect(verifyGitHubSignature('', body, SECRET)).toBe(false);
    // Undefined.
    expect(verifyGitHubSignature(undefined, body, SECRET)).toBe(false);
  });

  it('rejects when the secret is empty', () => {
    const body = 'x';
    const sig = sign(body, ''); // pre-compute against empty secret
    expect(verifyGitHubSignature(sig, body, '')).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// Event allow / deny
// ---------------------------------------------------------------------------

describe('isAllowedEvent / ALLOWED_EVENTS', () => {
  it('accepts the documented set of bus-eligible events', () => {
    for (const ev of [
      'push',
      'pull_request',
      'issues',
      'workflow_run',
      'check_run',
      'release',
    ]) {
      expect(isAllowedEvent(ev)).toBe(true);
      expect(ALLOWED_EVENTS.has(ev)).toBe(true);
    }
  });

  it('rejects ping (handshake) and any unknown events', () => {
    expect(isAllowedEvent('ping')).toBe(false);
    expect(isAllowedEvent('unknown')).toBe(false);
    expect(isAllowedEvent('')).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// Envelope construction
// ---------------------------------------------------------------------------

describe('buildBusEnvelope', () => {
  it('captures core repository/sender/installation fields', () => {
    const env = buildBusEnvelope(
      'pull_request',
      'deliv-123',
      {
        action: 'opened',
        repository: {
          full_name: 'kore-collective-pty-ltd/korenet',
          private: true,
          default_branch: 'main',
        },
        sender: { login: 'octocat', type: 'User' },
        installation: { id: 9999 },
      },
      new Date('2024-01-01T00:00:00.000Z')
    );
    expect(env.source).toBe('mcp-github-server');
    expect(env.topic).toBe('korenet-github-events');
    expect(env.timestamp).toBe('2024-01-01T00:00:00.000Z');
    expect(env.correlationId).toBe('deliv-123');
    expect(env.event).toBe('pull_request');
    expect(env.action).toBe('opened');
    expect(env.repository).toEqual({
      fullName: 'kore-collective-pty-ltd/korenet',
      private: true,
      defaultBranch: 'main',
    });
    expect(env.sender).toEqual({ login: 'octocat', type: 'User' });
    expect(env.installationId).toBe(9999);
  });

  it('tolerates missing repository / sender / installation', () => {
    const env = buildBusEnvelope('ping', 'd', {});
    expect(env.repository).toBeUndefined();
    expect(env.sender).toBeUndefined();
    expect(env.installationId).toBeUndefined();
    expect(env.action).toBeUndefined();
  });

  it('only sets repository when full_name is a string', () => {
    const env = buildBusEnvelope('push', 'd', {
      repository: { full_name: 42 as unknown as string, private: true },
    });
    expect(env.repository).toBeUndefined();
  });

  it('preserves the full payload verbatim', () => {
    const payload = {
      action: 'opened',
      pull_request: { number: 7, title: 'Add x' },
      repository: { full_name: 'a/b' },
    };
    const env = buildBusEnvelope('pull_request', 'd', payload);
    expect(env.payload).toBe(payload);
  });
});
