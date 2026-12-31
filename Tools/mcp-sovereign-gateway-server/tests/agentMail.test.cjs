const { test } = require('node:test');
const assert = require('node:assert/strict');

const {
  AGENT_MAIL_NAMESPACE,
  agentMailSlug,
  agentMailKey,
  buildAgentMailValue,
  connectorAddrs,
  agentMailRecipient,
} = require('../dist/index.js');

const CORR = '123e4567-e89b-42d3-a456-426614174000';

test('agent-mail namespace and key convention', () => {
  assert.equal(AGENT_MAIL_NAMESPACE, 'agent-mail');
  assert.equal(agentMailSlug('Admiral Togo'), 'admiral-togo');
  assert.equal(agentMailSlug('emperor-satoshi'), 'emperor-satoshi');
  assert.equal(agentMailSlug('!!!'), 'unknown');
  assert.equal(agentMailKey('Admiral Togo', CORR), `to::admiral-togo::${CORR}`);
});

test('buildAgentMailValue produces the agent-message envelope', () => {
  const v = buildAgentMailValue({
    to: 'admiral-togo', fromAgent: 'chatgpt-sovereign-connector',
    message: 'status?', correlationId: CORR, inReplyTo: 'corr-prev',
  });
  assert.equal(v.kind, 'agent-message');
  assert.equal(v.v, 1);
  assert.equal(v.to, 'admiral-togo');
  assert.equal(v.from.agent, 'chatgpt-sovereign-connector');
  assert.equal(v.from.asserted, true);
  assert.equal(v.correlationId, CORR);
  assert.equal(v.inReplyTo, 'corr-prev');
  assert.equal(v.message, 'status?');
  assert.equal(v.verified, false);
  assert.ok(v.replyTo);
  assert.ok(v.sentAtUtc);
});

test('connectorAddrs covers KoreID (when configured), connector slug but never broadcasts', () => {
  const addrs = connectorAddrs();
  assert.ok(addrs.has('chatgpt-sovereign-connector'));
  assert.ok(!addrs.has('fleet'));
  assert.ok(!addrs.has('*'));
});

test('agentMailRecipient matches only exact diagnostic message and ACK envelopes addressed to this connector', () => {
  const ours = { value: { kind: 'agent-message', to: 'chatgpt-sovereign-connector', message: 'hi' } };
  assert.equal(agentMailRecipient(ours), 'chatgpt-sovereign-connector');

  const broadcast = { value: { kind: 'agent-message', to: 'fleet', message: 'all' } };
  assert.equal(agentMailRecipient(broadcast), null);
  const ack = { value: { kind: 'agent-ack', to: 'chatgpt-sovereign-connector' } };
  assert.equal(agentMailRecipient(ack), 'chatgpt-sovereign-connector');
  assert.equal(agentMailRecipient({value:{kind:'agent-ack',to:['chatgpt-sovereign-connector']}}), null);

  const foreign = { value: { kind: 'agent-message', to: 'admiral-togo', message: 'not for us' } };
  assert.equal(agentMailRecipient(foreign), null);

  const notMail = { value: { kind: 'memory', key: 'x', value: {} } };
  assert.equal(agentMailRecipient(notMail), null);

  assert.equal(agentMailRecipient({ value: 'a string' }), null);
  assert.equal(agentMailRecipient({}), null);
  assert.equal(agentMailRecipient(null), null);
});
