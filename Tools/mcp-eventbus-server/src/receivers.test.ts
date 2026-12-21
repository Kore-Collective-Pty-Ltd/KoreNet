/**
 * Unit tests for the eventbus-server ReceiverRegistry.
 *
 * The Service Bus client is faked so the tests exercise only the registry's
 * own bookkeeping (key dedup, locked-message map, validation, shutdown), not
 * real broker behaviour.
 */

import type {
  ServiceBusClient,
  ServiceBusReceivedMessage,
  ServiceBusReceiver,
} from '@azure/service-bus';

import {
  ReceiverRegistry,
  SUBSCRIPTION_NAME_RE,
  receiverKey,
  serializeMessage,
  validateSubscriptionName,
} from './receivers';

// --------------------------------------------------------------------------
// Fakes
// --------------------------------------------------------------------------

function makeFakeReceiver(): { receiver: ServiceBusReceiver; closeCalls: number } {
  const state = { closeCalls: 0 };
  const receiver = {
    close: async () => {
      state.closeCalls += 1;
    },
  } as unknown as ServiceBusReceiver;
  return { receiver, closeCalls: state.closeCalls };
}

function makeFakeClient(): {
  client: ServiceBusClient;
  createCalls: Array<{ topic: string; subscriptionName: string }>;
  receivers: ServiceBusReceiver[];
} {
  const createCalls: Array<{ topic: string; subscriptionName: string }> = [];
  const receivers: ServiceBusReceiver[] = [];
  const client = {
    createReceiver: (topic: string, subscriptionName: string) => {
      createCalls.push({ topic, subscriptionName });
      const { receiver } = makeFakeReceiver();
      receivers.push(receiver);
      return receiver;
    },
  } as unknown as ServiceBusClient;
  return { client, createCalls, receivers };
}

function makeFakeMessage(overrides: Partial<ServiceBusReceivedMessage> = {}): ServiceBusReceivedMessage {
  return {
    messageId: 'msg-1',
    correlationId: 'corr-1',
    contentType: 'application/json',
    subject: 'test.subject',
    body: { hello: 'world' },
    applicationProperties: { source: 'unit-test' },
    enqueuedTimeUtc: new Date('2025-01-01T00:00:00.000Z'),
    sequenceNumber: 42n as unknown as bigint,
    deliveryCount: 1,
    lockToken: 'lock-token-abc',
    lockedUntilUtc: new Date('2025-01-01T00:00:30.000Z'),
    ...overrides,
  } as ServiceBusReceivedMessage;
}

// --------------------------------------------------------------------------
// validateSubscriptionName
// --------------------------------------------------------------------------

describe('validateSubscriptionName', () => {
  test.each([
    'a',
    'A',
    '0',
    'sub-1',
    'sub_1',
    'sub.1',
    'AbC.123_x-y',
    'a'.repeat(50),
  ])('accepts %s', (name) => {
    expect(() => validateSubscriptionName(name)).not.toThrow();
    expect(SUBSCRIPTION_NAME_RE.test(name)).toBe(true);
  });

  test.each([
    '',
    '_leading-underscore',
    '-leading-hyphen',
    '.leading-dot',
    'has space',
    'has/slash',
    'has\\backslash',
    'has\nnewline',
    'a'.repeat(51), // too long
    'sub#1',
  ])('rejects %s', (name) => {
    expect(() => validateSubscriptionName(name)).toThrow(/invalid subscriptionName/);
  });
});

// --------------------------------------------------------------------------
// receiverKey
// --------------------------------------------------------------------------

describe('receiverKey', () => {
  it('joins topic and subscription with a stable separator', () => {
    expect(receiverKey('korenet-payment-errors', 'sentinel-consumer')).toBe(
      'korenet-payment-errors__sentinel-consumer'
    );
  });

  it('does not collide for swapped values', () => {
    const a = receiverKey('a', 'b');
    const b = receiverKey('b', 'a');
    expect(a).not.toBe(b);
  });
});

// --------------------------------------------------------------------------
// serializeMessage
// --------------------------------------------------------------------------

describe('serializeMessage', () => {
  it('returns the public message envelope without lockToken when includeLockToken=false', () => {
    const out = serializeMessage(makeFakeMessage(), { includeLockToken: false });
    expect(out.messageId).toBe('msg-1');
    expect(out.correlationId).toBe('corr-1');
    expect(out.contentType).toBe('application/json');
    expect(out.subject).toBe('test.subject');
    expect(out.body).toEqual({ hello: 'world' });
    expect(out.applicationProperties).toEqual({ source: 'unit-test' });
    expect(out.enqueuedTimeUtc).toBe('2025-01-01T00:00:00.000Z');
    expect(out.sequenceNumber).toBe('42');
    expect(out.deliveryCount).toBe(1);
    expect(out.lockToken).toBeUndefined();
    expect(out.lockedUntilUtc).toBeUndefined();
  });

  it('includes lockToken and lockedUntilUtc when includeLockToken=true', () => {
    const out = serializeMessage(makeFakeMessage(), { includeLockToken: true });
    expect(out.lockToken).toBe('lock-token-abc');
    expect(out.lockedUntilUtc).toBe('2025-01-01T00:00:30.000Z');
  });

  it('omits enqueuedTimeUtc and sequenceNumber when missing', () => {
    const out = serializeMessage(
      makeFakeMessage({ enqueuedTimeUtc: undefined, sequenceNumber: undefined }),
      { includeLockToken: false }
    );
    expect(out.enqueuedTimeUtc).toBeUndefined();
    expect(out.sequenceNumber).toBeUndefined();
  });
});

// --------------------------------------------------------------------------
// ReceiverRegistry
// --------------------------------------------------------------------------

describe('ReceiverRegistry', () => {
  it('lazily creates a receiver per (topic, subscription)', () => {
    const { client, createCalls } = makeFakeClient();
    const registry = new ReceiverRegistry(client);

    registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    registry.getOrCreate('korenet-payment-errors', 'consumer-b');
    registry.getOrCreate('korenet-settlement-errors', 'consumer-a');

    expect(createCalls).toEqual([
      { topic: 'korenet-payment-errors', subscriptionName: 'consumer-a' },
      { topic: 'korenet-payment-errors', subscriptionName: 'consumer-b' },
      { topic: 'korenet-settlement-errors', subscriptionName: 'consumer-a' },
    ]);
    expect(registry._size()).toBe(3);
  });

  it('validates subscription name on getOrCreate', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    expect(() => registry.getOrCreate('korenet-payment-errors', 'has space')).toThrow(
      /invalid subscriptionName/
    );
  });

  it('registerLockedMessages indexes by lockToken and skips messages without one', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    const state = registry.getOrCreate('korenet-payment-errors', 'consumer-a');

    const m1 = makeFakeMessage({ lockToken: 'tok-1', messageId: 'm-1' });
    const m2 = makeFakeMessage({ lockToken: 'tok-2', messageId: 'm-2' });
    const m3 = makeFakeMessage({ lockToken: undefined, messageId: 'm-3' });

    registry.registerLockedMessages(state, [m1, m2, m3]);

    expect(state.locked.size).toBe(2);
    expect(state.locked.get('tok-1')?.messageId).toBe('m-1');
    expect(state.locked.get('tok-2')?.messageId).toBe('m-2');
  });

  it('takeLockedMessage returns the message for a known lockToken', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    const state = registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    const msg = makeFakeMessage({ lockToken: 'tok-1' });
    registry.registerLockedMessages(state, [msg]);

    const { message } = registry.takeLockedMessage(
      'korenet-payment-errors',
      'consumer-a',
      'tok-1'
    );
    expect(message.messageId).toBe(msg.messageId);
  });

  it('takeLockedMessage throws when no receiver exists for the (topic, sub)', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    expect(() =>
      registry.takeLockedMessage('korenet-payment-errors', 'never-receiver', 'tok-x')
    ).toThrow(/no active receiver/);
  });

  it('takeLockedMessage throws when lockToken is unknown', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    expect(() =>
      registry.takeLockedMessage('korenet-payment-errors', 'consumer-a', 'nope')
    ).toThrow(/is not held by this server/);
  });

  it('releaseLockedMessage removes only the targeted lockToken', () => {
    const { client } = makeFakeClient();
    const registry = new ReceiverRegistry(client);
    const state = registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    registry.registerLockedMessages(state, [
      makeFakeMessage({ lockToken: 'tok-1' }),
      makeFakeMessage({ lockToken: 'tok-2' }),
    ]);
    registry.releaseLockedMessage(state, 'tok-1');
    expect(state.locked.has('tok-1')).toBe(false);
    expect(state.locked.has('tok-2')).toBe(true);
  });

  it('shutdown closes every receiver and clears the registry', async () => {
    const closeSpies: Array<jest.Mock> = [];
    const client = {
      createReceiver: () => {
        const closeSpy = jest.fn(async () => {});
        closeSpies.push(closeSpy);
        return { close: closeSpy } as unknown as ServiceBusReceiver;
      },
    } as unknown as ServiceBusClient;
    const registry = new ReceiverRegistry(client);

    registry.getOrCreate('korenet-payment-errors', 'consumer-a');
    registry.getOrCreate('korenet-settlement-errors', 'consumer-b');

    await registry.shutdown();

    expect(closeSpies).toHaveLength(2);
    for (const spy of closeSpies) {
      expect(spy).toHaveBeenCalledTimes(1);
    }
    expect(registry._size()).toBe(0);
  });

  it('shutdown surfaces close() errors via the callback but still clears state', async () => {
    const client = {
      createReceiver: () =>
        ({
          close: async () => {
            throw new Error('close-failed');
          },
        } as unknown as ServiceBusReceiver),
    } as unknown as ServiceBusClient;
    const registry = new ReceiverRegistry(client);
    registry.getOrCreate('korenet-payment-errors', 'consumer-a');

    const onError = jest.fn();
    await registry.shutdown(onError);

    expect(onError).toHaveBeenCalledTimes(1);
    const [key, err] = onError.mock.calls[0]!;
    expect(key).toBe('korenet-payment-errors__consumer-a');
    expect((err as Error).message).toBe('close-failed');
    expect(registry._size()).toBe(0);
  });
});
