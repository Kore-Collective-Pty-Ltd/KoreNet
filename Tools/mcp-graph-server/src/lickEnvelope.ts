import { createHmac } from 'node:crypto';

export function graphSigningReady(secret: string | undefined): boolean {
  try {
    signGraphEnvelope({}, secret, 1);
    return true;
  } catch {
    return false;
  }
}

export function canonicalizeEnvelope(envelope: unknown): string {
  const serialized = JSON.stringify(envelope);
  if (!serialized) throw new Error('Graph envelope is not JSON');
  return serialized.replace(/"(?:\\.|[^"\\])*"/g, (token) => {
    const value = JSON.parse(token) as string;
    let encoded = '"';
    for (let index = 0; index < value.length; index += 1) {
      const character = value[index];
      const code = value.charCodeAt(index);
      const shortEscapes: Record<string, string> = { '\b': '\\b', '\t': '\\t', '\n': '\\n', '\f': '\\f', '\r': '\\r', '\\': '\\\\' };
      if (shortEscapes[character]) encoded += shortEscapes[character];
      else if (code < 32 || code >= 127 || '\"&\'<>+`'.includes(character)) encoded += `\\u${code.toString(16).toUpperCase().padStart(4, '0')}`;
      else encoded += character;
    }
    return `${encoded}"`;
  });
}

export function signGraphEnvelope(envelope: unknown, secret: string | undefined, timestamp: number) {
  if (!secret || !Number.isSafeInteger(timestamp) || timestamp < 1) throw new Error('Graph LICK signing configuration unavailable');
  const compact = secret.replace(/\s/g, '');
  const base64 = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/;
  const key = compact.length > 0 && base64.test(compact) ? Buffer.from(compact, 'base64') : Buffer.from(secret, 'utf8');
  if (key.length < 32) throw new Error('Graph LICK signing key must contain at least 32 bytes');
  const body = canonicalizeEnvelope(envelope);
  return {
    body,
    properties: {
      'X-Kore-LICK-Timestamp': timestamp,
      'X-Kore-LICK-Signature': createHmac('sha256', key).update(`${body}\n${timestamp}`, 'utf8').digest('hex'),
    },
  };
}