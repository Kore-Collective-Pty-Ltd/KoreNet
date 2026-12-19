import { createHmac } from 'crypto';

/**
 * LICK HMAC-SHA256 signing helpers matching Common.Fabric.Security.LickSigner.
 *
 * The KoreNet API authenticates machine callers with x-lick-sig/x-lick-ts over
 * canonicalJson(body) + "\n" + unixTimestamp. Canonicalization must match
 * System.Text.Json exactly: compact JSON, original object order, and the
 * default encoder's uppercase unicode escapes. Matching only JSON.stringify is
 * insufficient because .NET escapes quotes as \u0022 and also escapes
 * HTML-sensitive ASCII characters in string values.
 */

/**
 * Escape a JSON string exactly like System.Text.Json's default encoder. This
 * is stricter than JSON.stringify: HTML-sensitive ASCII characters and every
 * non-ASCII UTF-16 code unit are emitted as uppercase \uXXXX escapes, and the
 * quote character is emitted as \u0022 rather than \". Matching this contract
 * is load-bearing because the .NET verifier canonicalizes the received bytes
 * before recomputing the HMAC.
 */
function escapeSystemTextJsonString(value: string): string {
  const backslash = String.fromCharCode(92);
  let out = '"';
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code === 0x5c) {
      out += backslash + backslash;
    } else if (code === 0x08) {
      out += backslash + 'b';
    } else if (code === 0x09) {
      out += backslash + 't';
    } else if (code === 0x0a) {
      out += backslash + 'n';
    } else if (code === 0x0c) {
      out += backslash + 'f';
    } else if (code === 0x0d) {
      out += backslash + 'r';
    } else if (
      code === 0x22 || // "
      code === 0x26 || // &
      code === 0x27 || // '
      code === 0x2b || // +
      code === 0x3c || // <
      code === 0x3e || // >
      code === 0x60 || // `
      code < 0x20 ||
      code > 0x7e
    ) {
      out += backslash + 'u' + code.toString(16).toUpperCase().padStart(4, '0');
    } else {
      out += value[i];
    }
  }
  return `${out}"`;
}

function serializeSystemTextJson(value: unknown): string {
  if (value === null) return 'null';
  if (typeof value === 'string') return escapeSystemTextJsonString(value);
  if (typeof value === 'number' || typeof value === 'boolean') return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(serializeSystemTextJson).join(',')}]`;
  if (typeof value === 'object') {
    return `{${Object.entries(value as Record<string, unknown>)
      .map(([key, entry]) => `${escapeSystemTextJsonString(key)}:${serializeSystemTextJson(entry)}`)
      .join(',')}}`;
  }
  throw new Error('Unsupported JSON value in LICK body');
}

export function canonicalizeLickBody(body: string): string {
  if (!body || !body.trim()) return '';
  try {
    return serializeSystemTextJson(JSON.parse(body));
  } catch {
    return body.trim();
  }
}

/**
 * Decode a LICK key exactly like the .NET signer: first try strict base64;
 * if that fails, use the secret's UTF-8 bytes. This matters because operators
 * have historically provisioned both base64 and plain-text key material.
 */
export function decodeLickKey(secret: string): Buffer {
  const compact = secret.replace(/\s+/g, '');
  const strictBase64 = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(compact);
  if (compact.length > 0 && compact.length % 4 === 0 && strictBase64) {
    return Buffer.from(compact, 'base64');
  }
  return Buffer.from(secret, 'utf8');
}

export function signLickBody(body: string, timestamp: string, secret: string): string {
  const canonical = canonicalizeLickBody(body);
  return createHmac('sha256', decodeLickKey(secret))
    .update(`${canonical}\n${timestamp}`, 'utf8')
    .digest('hex');
}

export function lickHeadersForBody(
  body: string,
  secret: string,
  agentId: string,
  timestamp?: string,
): Record<string, string> {
  const ts = timestamp ?? Math.floor(Date.now() / 1000).toString();
  return {
    'x-lick-sig': signLickBody(body, ts, secret),
    'x-lick-ts': ts,
    'x-lick-agent': agentId,
    'x-lick-variant': 'sovereign',
  };
}
