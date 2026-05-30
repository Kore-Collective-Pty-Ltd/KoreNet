/**
 * Unit tests for the Graph subscription / notification helpers.
 *
 * Pure helpers; no Graph SDK, no Service Bus, no network.
 */

import {
  assertValidGraphSubscriptionId,
  buildBusEnvelope,
  buildCreateChannelSubscriptionRequest,
  buildCreateMailSubscriptionRequest,
  buildRenewSubscriptionRequest,
  CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES,
  CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
  MAIL_SUBSCRIPTION_LIFETIME_MINUTES,
  MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
  classifyBatch,
  clientStateMatches,
  extractValidationToken,
  isValidGraphSubscriptionId,
  type ChangeNotificationBatch,
} from './subscriptions';

// ---------------------------------------------------------------------------
// extractValidationToken
// ---------------------------------------------------------------------------

describe('extractValidationToken', () => {
  it('returns the validationToken when present as a string', () => {
    expect(extractValidationToken({ validationToken: 'abc123' })).toBe('abc123');
  });

  it('returns the first element when validationToken is an array', () => {
    expect(extractValidationToken({ validationToken: ['t1', 't2'] })).toBe('t1');
  });

  it('returns null when validationToken is missing', () => {
    expect(extractValidationToken({})).toBeNull();
    expect(extractValidationToken(undefined)).toBeNull();
  });

  it('returns null when validationToken is empty', () => {
    expect(extractValidationToken({ validationToken: '' })).toBeNull();
    expect(extractValidationToken({ validationToken: [] })).toBeNull();
  });

  it('returns null when validationToken is not a string', () => {
    expect(extractValidationToken({ validationToken: 42 })).toBeNull();
    expect(extractValidationToken({ validationToken: { nested: 'x' } })).toBeNull();
  });
});

// ---------------------------------------------------------------------------
// clientStateMatches
// ---------------------------------------------------------------------------

describe('clientStateMatches', () => {
  it('returns true on exact byte-for-byte match', () => {
    expect(clientStateMatches('shared-secret-1234', 'shared-secret-1234')).toBe(true);
  });

  it('returns false on any mismatch', () => {
    expect(clientStateMatches('shared-secret-1234', 'shared-secret-XXXX')).toBe(false);
    expect(clientStateMatches('shared-secret-1234X', 'shared-secret-1234')).toBe(false);
  });

  it('rejects empty / undefined actual values', () => {
    expect(clientStateMatches(undefined, 'expected')).toBe(false);
    expect(clientStateMatches('', 'expected')).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// classifyBatch
// ---------------------------------------------------------------------------

describe('classifyBatch', () => {
  const secret = 'shared-secret-1234';
  const goodNotification = {
    subscriptionId: 'sub-1',
    subscriptionExpirationDateTime: '2025-01-01T00:55:00.000Z',
    changeType: 'created',
    resource: '/teams/T/channels/C/messages/M',
    clientState: secret,
  };

  it('accepts notifications whose clientState matches', () => {
    const batch: ChangeNotificationBatch = { value: [goodNotification] };
    const out = classifyBatch(batch, secret);
    expect(out.accepted).toHaveLength(1);
    expect(out.rejected).toHaveLength(0);
  });

  it('rejects notifications whose clientState does not match', () => {
    const batch: ChangeNotificationBatch = {
      value: [{ ...goodNotification, clientState: 'wrong' }],
    };
    const out = classifyBatch(batch, secret);
    expect(out.accepted).toHaveLength(0);
    expect(out.rejected).toEqual([{ index: 0, reason: 'clientState mismatch' }]);
  });

  it('rejects notifications missing subscriptionId / resource', () => {
    const batch = {
      value: [
        { ...goodNotification, subscriptionId: undefined as unknown as string },
        { ...goodNotification, resource: undefined as unknown as string },
      ],
    };
    const out = classifyBatch(batch as ChangeNotificationBatch, secret);
    expect(out.accepted).toHaveLength(0);
    expect(out.rejected).toEqual([
      { index: 0, reason: 'missing subscriptionId' },
      { index: 1, reason: 'missing resource' },
    ]);
  });

  it('rejects malformed payloads with no value array', () => {
    const out = classifyBatch({} as ChangeNotificationBatch, secret);
    expect(out.accepted).toHaveLength(0);
    expect(out.rejected).toEqual([{ index: -1, reason: 'no value[] in payload' }]);
  });

  it('partial acceptance: keeps the valid ones, reports the bad ones', () => {
    const batch: ChangeNotificationBatch = {
      value: [
        goodNotification,
        { ...goodNotification, clientState: 'nope' },
        { ...goodNotification, subscriptionId: 'sub-2' },
      ],
    };
    const out = classifyBatch(batch, secret);
    expect(out.accepted).toHaveLength(2);
    expect(out.rejected).toEqual([{ index: 1, reason: 'clientState mismatch' }]);
    expect(out.accepted.map((n) => n.subscriptionId)).toEqual(['sub-1', 'sub-2']);
  });
});

// ---------------------------------------------------------------------------
// buildBusEnvelope
// ---------------------------------------------------------------------------

describe('buildBusEnvelope', () => {
  it('emits a stable envelope shape with all expected fields', () => {
    const now = new Date('2025-01-01T00:00:00.000Z');
    const env = buildBusEnvelope(
      {
        subscriptionId: 'sub-1',
        subscriptionExpirationDateTime: '2025-01-01T00:55:00.000Z',
        changeType: 'created',
        resource: '/teams/T/channels/C/messages/M',
        resourceData: { id: 'M', '@odata.type': '#Microsoft.Graph.chatMessage' },
        tenantId: 'tenant-1',
        clientState: 'shared-secret-1234',
      },
      'corr-1',
      now
    );
    expect(env).toEqual({
      correlationId: 'corr-1',
      source: 'mcp-graph-server',
      topic: 'korenet-graph-events',
      timestamp: '2025-01-01T00:00:00.000Z',
      subscriptionId: 'sub-1',
      changeType: 'created',
      resource: '/teams/T/channels/C/messages/M',
      resourceData: { id: 'M', '@odata.type': '#Microsoft.Graph.chatMessage' },
      tenantId: 'tenant-1',
      subscriptionExpirationDateTime: '2025-01-01T00:55:00.000Z',
    });
  });

  it('never leaks clientState into the envelope', () => {
    const env = buildBusEnvelope(
      {
        subscriptionId: 's',
        subscriptionExpirationDateTime: '2025-01-01T00:55:00.000Z',
        changeType: 'created',
        resource: '/x',
        clientState: 'secret-do-not-publish',
      },
      'c'
    );
    expect(JSON.stringify(env)).not.toContain('secret-do-not-publish');
  });
});

// ---------------------------------------------------------------------------
// buildCreateChannelSubscriptionRequest
// ---------------------------------------------------------------------------

describe('buildCreateChannelSubscriptionRequest', () => {
  const baseInput = {
    teamId: 'team-uuid-aaaa',
    channelId: '19:channel.id@thread.tacv2',
    notificationUrl: 'https://graph.korenet.cloud/api/graph/notifications',
    clientState: 'shared-secret-1234',
    now: new Date('2025-01-01T00:00:00.000Z'),
  };

  it('builds a valid subscription request body with default lifetime', () => {
    const req = buildCreateChannelSubscriptionRequest(baseInput);
    expect(req.changeType).toBe('created,updated');
    expect(req.notificationUrl).toBe(baseInput.notificationUrl);
    expect(req.resource).toBe(`/teams/${baseInput.teamId}/channels/${baseInput.channelId}/messages`);
    expect(req.clientState).toBe(baseInput.clientState);
    expect(req.expirationDateTime).toBe(
      new Date(baseInput.now.getTime() + CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES * 60_000).toISOString()
    );
  });

  it('respects custom expirationMinutes within bounds', () => {
    const req = buildCreateChannelSubscriptionRequest({ ...baseInput, expirationMinutes: 10 });
    expect(req.expirationDateTime).toBe(
      new Date(baseInput.now.getTime() + 10 * 60_000).toISOString()
    );
  });

  it('rejects http:// notificationUrl', () => {
    expect(() =>
      buildCreateChannelSubscriptionRequest({
        ...baseInput,
        notificationUrl: 'http://insecure.local/api/graph/notifications',
      })
    ).toThrow(/notificationUrl must be https:\/\//);
  });

  it('rejects empty / short clientState', () => {
    expect(() => buildCreateChannelSubscriptionRequest({ ...baseInput, clientState: 'short' })).toThrow(
      /clientState must be at least 16 chars/
    );
  });

  it('rejects expirationMinutes outside [1, 60]', () => {
    expect(() => buildCreateChannelSubscriptionRequest({ ...baseInput, expirationMinutes: 0 })).toThrow(
      /expirationMinutes must be in/
    );
    expect(() =>
      buildCreateChannelSubscriptionRequest({
        ...baseInput,
        expirationMinutes: CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES + 1,
      })
    ).toThrow(/expirationMinutes must be in/);
  });

  it('rejects bogus teamId / channelId', () => {
    expect(() =>
      buildCreateChannelSubscriptionRequest({ ...baseInput, teamId: 'has space' })
    ).toThrow(/invalid teamId/);
    expect(() =>
      buildCreateChannelSubscriptionRequest({ ...baseInput, channelId: 'has/slash' })
    ).toThrow(/invalid channelId/);
  });
});


// ---------------------------------------------------------------------------
// buildCreateMailSubscriptionRequest
// ---------------------------------------------------------------------------

describe('buildCreateMailSubscriptionRequest', () => {
  const baseInput = {
    mailboxUpn: 'acbops@korenet.cloud',
    notificationUrl: 'https://mcp-graph.korenet.cloud/api/graph/notifications',
    clientState: 'shared-secret-1234',
    now: new Date('2025-01-01T00:00:00.000Z'),
  };

  it('builds a valid Inbox subscription request body with default lifetime', () => {
    const req = buildCreateMailSubscriptionRequest(baseInput);
    expect(req.changeType).toBe('created');
    expect(req.notificationUrl).toBe(baseInput.notificationUrl);
    expect(req.resource).toBe("/users/acbops@korenet.cloud/mailFolders('Inbox')/messages");
    expect(req.clientState).toBe(baseInput.clientState);
    expect(req.expirationDateTime).toBe(
      new Date(baseInput.now.getTime() + MAIL_SUBSCRIPTION_LIFETIME_MINUTES * 60_000).toISOString()
    );
  });

  it('respects custom expirationMinutes within mail bounds', () => {
    const req = buildCreateMailSubscriptionRequest({
      ...baseInput,
      expirationMinutes: MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
    });
    expect(req.expirationDateTime).toBe(
      new Date(baseInput.now.getTime() + MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES * 60_000).toISOString()
    );
  });

  it('rejects invalid mailbox UPN and out-of-range lifetime', () => {
    expect(() =>
      buildCreateMailSubscriptionRequest({ ...baseInput, mailboxUpn: 'not a mailbox' })
    ).toThrow(/invalid mailboxUpn/);
    expect(() =>
      buildCreateMailSubscriptionRequest({
        ...baseInput,
        expirationMinutes: MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES + 1,
      })
    ).toThrow(/expirationMinutes must be in/);
  });
});

// ---------------------------------------------------------------------------
// buildRenewSubscriptionRequest
// ---------------------------------------------------------------------------

describe('buildRenewSubscriptionRequest', () => {
  it('returns expirationDateTime in ISO format', () => {
    const req = buildRenewSubscriptionRequest({
      expirationMinutes: 30,
      now: new Date('2025-01-01T00:00:00.000Z'),
    });
    expect(req.expirationDateTime).toBe('2025-01-01T00:30:00.000Z');
  });

  it('defaults to CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES if no input', () => {
    const before = Date.now();
    const req = buildRenewSubscriptionRequest();
    const exp = new Date(req.expirationDateTime).getTime();
    const expectedMin = before + (CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES - 1) * 60_000;
    const expectedMax = Date.now() + (CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES + 1) * 60_000;
    expect(exp).toBeGreaterThanOrEqual(expectedMin);
    expect(exp).toBeLessThanOrEqual(expectedMax);
  });

  it('rejects out-of-range minutes', () => {
    expect(() => buildRenewSubscriptionRequest({ expirationMinutes: 0 })).toThrow(
      /expirationMinutes must be in/
    );
    expect(() =>
      buildRenewSubscriptionRequest({
        expirationMinutes: CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES + 1,
      })
    ).toThrow(/expirationMinutes must be in/);
  });

  it('supports mail renewal lifetimes up to the Graph mail cap', () => {
    const req = buildRenewSubscriptionRequest({
      resourceType: 'mail',
      expirationMinutes: MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
      now: new Date('2025-01-01T00:00:00.000Z'),
    });
    expect(req.expirationDateTime).toBe('2025-01-03T22:30:00.000Z');
  });

  it('defaults mail renewal below the Graph max to leave a renewal buffer', () => {
    const req = buildRenewSubscriptionRequest({
      resourceType: 'mail',
      now: new Date('2025-01-01T00:00:00.000Z'),
    });
    expect(req.expirationDateTime).toBe(
      new Date(
        new Date('2025-01-01T00:00:00.000Z').getTime() +
          MAIL_SUBSCRIPTION_LIFETIME_MINUTES * 60_000
      ).toISOString()
    );
  });
});

// ---------------------------------------------------------------------------
// Graph subscriptionId validation (path-injection guard).
// ---------------------------------------------------------------------------

describe('isValidGraphSubscriptionId / assertValidGraphSubscriptionId', () => {
  it('accepts canonical GUIDs', () => {
    expect(isValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e-78aaeec0debf')).toBe(true);
    expect(isValidGraphSubscriptionId('00000000-0000-0000-0000-000000000000')).toBe(true);
    expect(isValidGraphSubscriptionId('FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF')).toBe(true);
  });

  it('rejects empty / non-string inputs', () => {
    expect(isValidGraphSubscriptionId('')).toBe(false);
    expect(isValidGraphSubscriptionId(undefined)).toBe(false);
    expect(isValidGraphSubscriptionId(null)).toBe(false);
    expect(isValidGraphSubscriptionId(123)).toBe(false);
    expect(isValidGraphSubscriptionId({})).toBe(false);
  });

  it('rejects path-injection-shaped values', () => {
    expect(isValidGraphSubscriptionId('foo/../../me/messages')).toBe(false);
    expect(isValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e-78aaeec0debf/me')).toBe(false);
    expect(
      isValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e-78aaeec0debf?$expand=foo')
    ).toBe(false);
    expect(isValidGraphSubscriptionId('../etc/passwd')).toBe(false);
    expect(isValidGraphSubscriptionId('b8d3b6fb aa92 4ee4 9c0e 78aaeec0debf')).toBe(false);
  });

  it('rejects truncated or malformed GUIDs', () => {
    expect(isValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e-78aaeec0deb')).toBe(false);
    expect(isValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e78aaeec0debf')).toBe(false);
    expect(isValidGraphSubscriptionId('zzzzzzzz-aa92-4ee4-9c0e-78aaeec0debf')).toBe(false);
  });

  it('assertValidGraphSubscriptionId throws on invalid, passes on valid', () => {
    expect(() => assertValidGraphSubscriptionId('foo/../../me')).toThrow(
      /must be a Graph GUID/
    );
    expect(() =>
      assertValidGraphSubscriptionId('b8d3b6fb-aa92-4ee4-9c0e-78aaeec0debf')
    ).not.toThrow();
  });
});
