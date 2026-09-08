import { canonicalizeEnvelope, graphSigningReady, signGraphEnvelope } from './lickEnvelope';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const key = Buffer.from('0123456789abcdef0123456789abcdef').toString('base64');
test('readiness fails closed without usable signing configuration', () => {
  expect(graphSigningReady(undefined)).toBe(false);
  expect(graphSigningReady('short')).toBe(false);
  expect(graphSigningReady(key)).toBe(true);
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const readiness = source.slice(source.indexOf("app.get('/readyz'"), source.indexOf('// Inbound webhook endpoint'));
  expect(readiness).toContain('if (!graphSigningReady(');
  expect(readiness).toContain("status(503).json({ status: 'not ready', reason: 'Graph LICK signing configuration unavailable'");
});
test('publisher preserves object body and adds consumer signature properties', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('body: envelope,');
  expect(source).toContain('...signed.properties,');
});
test('matches System.Text.Json and HMACSHA256 independently generated .NET vector', () => {
  const envelope = { resource: "teams('team')/messages('id')", text: 'a+b<&>"\u00e9', correlationId: 'fixture' };
  const signed = signGraphEnvelope(envelope, key, 1700000000);
  expect(signed.body).toBe('{"resource":"teams(\\u0027team\\u0027)/messages(\\u0027id\\u0027)","text":"a\\u002Bb\\u003C\\u0026\\u003E\\u0022\\u00E9","correlationId":"fixture"}');
  expect(signed.properties['X-Kore-LICK-Signature']).toBe('f80dc39a4d0cf05465f350b8a590983d6cc7fca4665e9451a080024643c17246');
});
test('preserves JSON values including controls, trailing slash and supplementary unicode', () => {
  const envelope = { text: '\\\n\t\b\r\f\u0000\ud83d\ude00', values: [true, null, 123] };
  expect(JSON.parse(canonicalizeEnvelope(envelope))).toEqual(envelope);
});
test('refuses absent or undersized keys and invalid timestamps', () => {
  expect(() => signGraphEnvelope({}, undefined, 1700000000)).toThrow();
  expect(() => signGraphEnvelope({}, 'short', 1700000000)).toThrow();
  expect(() => signGraphEnvelope({}, key, NaN)).toThrow();
});
test('signature binds payload and timestamp', () => {
  const first = signGraphEnvelope({ value: 1 }, key, 1700000000).properties['X-Kore-LICK-Signature'];
  expect(signGraphEnvelope({ value: 2 }, key, 1700000000).properties['X-Kore-LICK-Signature']).not.toBe(first);
  expect(signGraphEnvelope({ value: 1 }, key, 1700000001).properties['X-Kore-LICK-Signature']).not.toBe(first);
});