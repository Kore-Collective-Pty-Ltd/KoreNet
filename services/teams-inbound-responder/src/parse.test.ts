import {
  parseResource,
  extractSegment,
  shouldReply,
  htmlToText,
  isTransientError,
  parseChannelRoutes,
  type GraphChatMessage,
} from './parse.js';

describe('extractSegment', () => {
  it('parses OData function encoding teams(\'id\')', () => {
    const r = "teams('fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4')/channels('19:abc@thread.tacv2')/messages('1690')";
    expect(extractSegment(r, 'teams')).toBe('fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4');
    expect(extractSegment(r, 'channels')).toBe('19:abc@thread.tacv2');
    expect(extractSegment(r, 'messages')).toBe('1690');
  });

  it('parses path encoding teams/id', () => {
    const r = '/teams/team-1/channels/19:xyz@thread.tacv2/messages/42';
    expect(extractSegment(r, 'teams')).toBe('team-1');
    expect(extractSegment(r, 'channels')).toBe('19:xyz@thread.tacv2');
    expect(extractSegment(r, 'messages')).toBe('42');
  });
});

describe('parseResource', () => {
  it('classifies a channel message (function encoding)', () => {
    const ref = parseResource("teams('t1')/channels('19:c1@thread.tacv2')/messages('99')");
    expect(ref).toEqual({ kind: 'channel', teamId: 't1', channelId: '19:c1@thread.tacv2', messageId: '99' });
  });

  it('classifies a channel message (path encoding)', () => {
    const ref = parseResource('/teams/t1/channels/19:c1@thread.tacv2/messages/99');
    expect(ref).toEqual({ kind: 'channel', teamId: 't1', channelId: '19:c1@thread.tacv2', messageId: '99' });
  });

  it('classifies a mail message', () => {
    expect(parseResource("Users/u1/Messages/m1").kind).toBe('mail');
    expect(parseResource("/users/acbops@korenet.cloud/mailFolders('Inbox')/messages/m1").kind).toBe('mail');
  });

  it('returns unknown for missing/garbage', () => {
    expect(parseResource(undefined).kind).toBe('unknown');
    expect(parseResource('').kind).toBe('unknown');
    expect(parseResource('/some/other/thing').kind).toBe('unknown');
  });
});

describe('htmlToText', () => {
  it('strips tags and decodes entities', () => {
    expect(htmlToText('<p>hello&nbsp;<b>world</b></p>')).toBe('hello world');
    expect(htmlToText('a<br/>b')).toBe('a\nb');
    expect(htmlToText('&lt;tag&gt; &amp; more')).toBe('<tag> & more');
  });

  it('handles empty/undefined', () => {
    expect(htmlToText(undefined)).toBe('');
    expect(htmlToText('')).toBe('');
    expect(htmlToText('   <p></p>  ')).toBe('');
  });
});

describe('shouldReply (loop guard is the critical invariant)', () => {
  const userMsg: GraphChatMessage = {
    messageType: 'message',
    body: { contentType: 'html', content: '<p>hi benjii</p>' },
    from: { user: { id: 'user-1', displayName: 'Bryan' }, application: null },
  };

  it('replies to an ordinary human message', () => {
    expect(shouldReply(userMsg, { respondToApplications: false }).reply).toBe(true);
  });

  it('NEVER replies to an application-authored message by default (loop guard)', () => {
    const botMsg: GraphChatMessage = {
      messageType: 'message',
      body: { content: '<p>an automated reply</p>' },
      from: { application: { id: 'app-1', displayName: 'KoreNet Bot' } },
    };
    const d = shouldReply(botMsg, { respondToApplications: false });
    expect(d.reply).toBe(false);
    expect(d.reason).toMatch(/loop guard/);
  });

  it('always skips self-authored even when respondToApplications=true', () => {
    const selfMsg: GraphChatMessage = {
      messageType: 'message',
      body: { content: '<p>my own reply</p>' },
      from: { application: { id: 'self-app', displayName: 'Responder' } },
    };
    const d = shouldReply(selfMsg, { respondToApplications: true, selfApplicationId: 'self-app' });
    expect(d.reply).toBe(false);
    expect(d.reason).toMatch(/self-authored/);
  });

  it('skips system event messages', () => {
    expect(shouldReply({ ...userMsg, messageType: 'systemEventMessage' }, { respondToApplications: false }).reply).toBe(false);
  });

  it('skips empty body and deleted messages', () => {
    expect(shouldReply({ ...userMsg, body: { content: '' } }, { respondToApplications: false }).reply).toBe(false);
    expect(shouldReply({ ...userMsg, deletedDateTime: '2026-07-27T00:00:00Z' }, { respondToApplications: false }).reply).toBe(false);
  });

  it('fail-closed on undefined', () => {
    expect(shouldReply(undefined, { respondToApplications: false }).reply).toBe(false);
  });

  it('backlog guard: skips messages older than maxAgeMinutes but replies to fresh', () => {
    const nowMs = Date.parse('2026-07-27T12:00:00Z');
    const stale: GraphChatMessage = { ...userMsg, createdDateTime: '2026-07-27T11:00:00Z' }; // 60m old
    const fresh: GraphChatMessage = { ...userMsg, createdDateTime: '2026-07-27T11:58:00Z' }; // 2m old
    const staleD = shouldReply(stale, { respondToApplications: false, maxAgeMinutes: 15, nowMs });
    expect(staleD.reply).toBe(false);
    expect(staleD.reason).toMatch(/stale.*backlog guard/);
    expect(shouldReply(fresh, { respondToApplications: false, maxAgeMinutes: 15, nowMs }).reply).toBe(true);
  });
});

describe('isTransientError', () => {
  it('treats 5xx / 429 / network as transient', () => {
    expect(isTransientError(new Error('Graph returned 503'))).toBe(true);
    expect(isTransientError({ statusCode: 500 })).toBe(true);
    expect(isTransientError({ statusCode: 429 })).toBe(true);
    expect(isTransientError(new Error('ECONNRESET'))).toBe(true);
  });

  it('treats 4xx (non-429) / parse errors as permanent', () => {
    expect(isTransientError({ statusCode: 400 })).toBe(false);
    expect(isTransientError({ statusCode: 404 })).toBe(false);
    expect(isTransientError(new Error('bad envelope json'))).toBe(false);
  });
});

describe('parseChannelRoutes', () => {
  it('parses ai-reply and crm-desk routes', () => {
    const m = parseChannelRoutes(JSON.stringify({
      '19:askbenjii@thread.tacv2': { mode: 'ai-reply', label: 'Ask Benjii' },
      '19:ops@thread.tacv2': { mode: 'crm-desk', desk: 'ops', label: 'KoreOps' },
    }));
    expect(m.get('19:askbenjii@thread.tacv2')).toEqual({ mode: 'ai-reply', label: 'Ask Benjii' });
    expect(m.get('19:ops@thread.tacv2')).toEqual({ mode: 'crm-desk', desk: 'OPS', label: 'KoreOps' });
  });

  it('skips crm-desk routes without a desk', () => {
    const m = parseChannelRoutes(JSON.stringify({ '19:x@thread.tacv2': { mode: 'crm-desk' } }));
    expect(m.has('19:x@thread.tacv2')).toBe(false);
  });

  it('skips entries with an invalid mode', () => {
    const m = parseChannelRoutes(JSON.stringify({ '19:x@thread.tacv2': { mode: 'delete-everything' } }));
    expect(m.size).toBe(0);
  });

  it('fail-closed on malformed / empty JSON', () => {
    expect(parseChannelRoutes('not json').size).toBe(0);
    expect(parseChannelRoutes('').size).toBe(0);
    expect(parseChannelRoutes(undefined).size).toBe(0);
    expect(parseChannelRoutes('[]').size).toBe(0);
  });

  it('normalizes desk + category to upper-case and keeps category', () => {
    const m = parseChannelRoutes(JSON.stringify({
      '19:s@thread.tacv2': { mode: 'crm-desk', desk: 'ops', category: 'sentinel', label: 'Sentinel' },
    }));
    expect(m.get('19:s@thread.tacv2')).toEqual({ mode: 'crm-desk', desk: 'OPS', category: 'SENTINEL', label: 'Sentinel' });
  });
});
