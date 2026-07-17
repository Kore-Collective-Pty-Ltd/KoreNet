import { describe, expect, it } from 'vitest';
import { sanitizeInputItems, sanitizeRequestPayload } from '../aiClient';

describe('aiClient payload sanitizer', () => {
  it('removes invalid input item ids such as thinking_0', () => {
    const input = [
      { id: 'thinking_0', role: 'assistant', content: 'scratchpad' },
      { id: '  custom-id  ', role: 'assistant', content: 'another' },
      { role: 'user', content: 'hello' },
    ];

    const sanitized = sanitizeInputItems(input) as Array<Record<string, unknown>>;

    expect(sanitized).toHaveLength(3);
    expect(sanitized[0].id).toBeUndefined();
    expect(sanitized[1].id).toBeUndefined();
    expect(sanitized[2].id).toBeUndefined();
  });

  it('keeps valid rs ids and trims whitespace', () => {
    const input = [
      { id: ' rs_abc123 ', role: 'assistant', content: 'ok' },
      { id: 'rs-item-456', role: 'assistant', content: 'ok2' },
    ];

    const sanitized = sanitizeInputItems(input) as Array<Record<string, unknown>>;

    expect(sanitized[0].id).toBe('rs_abc123');
    expect(sanitized[1].id).toBe('rs-item-456');
  });

  it('sanitizes payload input and enforces stream flag when requested', () => {
    const request = {
      model: 'gpt-4o',
      messages: [
        { role: 'system' as const, content: 'system message', timestamp: new Date() },
        { role: 'user' as const, content: 'hello world', timestamp: new Date() },
      ],
      context: {
        pageContext: 'admin',
        user: {
          username: 'tester',
          role: 'admin',
          koreId: 'KR-1',
        },
        dashboards: ['ops'],
        services: ['kore-oracle'],
      },
      tools: ['kore-oracle'],
      input: [
        { id: 'thinking_0', role: 'assistant', content: 'remove me' },
        { id: ' rs_789 ', role: 'assistant', content: 'keep me' },
      ],
    } as unknown as Parameters<typeof sanitizeRequestPayload>[0];

    const sanitized = sanitizeRequestPayload(request, true) as Record<string, unknown>;

    expect(Array.isArray(sanitized.messages)).toBe(true);
    expect((sanitized.messages as Array<Record<string, unknown>>)[0].timestamp).toBeUndefined();
    expect(sanitized.stream).toBe(true);

    const sanitizedInput = sanitized.input as Array<Record<string, unknown>>;
    expect(sanitizedInput[0].id).toBeUndefined();
    expect(sanitizedInput[1].id).toBe('rs_789');
  });
});
