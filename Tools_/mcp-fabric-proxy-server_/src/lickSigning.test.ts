import {
  canonicalizeLickBody,
  decodeLickKey,
  lickHeadersForBody,
  signLickBody,
} from './lickSigning';

const BODY = '{"operation":"sql.execute","entityId":"e","payload":{"a":1}}';
const TS = '1700000000';

describe('lickSigning', () => {
  it('canonicalizes valid JSON compactly while preserving property order', () => {
    expect(canonicalizeLickBody('{ "z": 1, "a": { "b": true } }')).toBe('{"z":1,"a":{"b":true}}');
  });

  it('matches System.Text.Json escaping for HTML-sensitive and non-ASCII content', () => {
    const bs = String.fromCharCode(92);
    const inputText = String.fromCharCode(0xe9) + "<>&'" + String.fromCharCode(43, 32, 92, 32, 34);
    const body = JSON.stringify({ s: inputText, n: 1 });
    expect(canonicalizeLickBody(body)).toBe(
      `{"s":"${bs}u00E9${bs}u003C${bs}u003E${bs}u0026${bs}u0027${bs}u002B ${bs}${bs} ${bs}u0022","n":1}`,
    );
  });

  it('matches System.Text.Json escaping for control characters', () => {
    const bs = String.fromCharCode(92);
    const input = String.fromCharCode(11, 26, 8, 10);
    expect(canonicalizeLickBody(JSON.stringify({ c: input }))).toBe(
      `{"c":"${bs}u000B${bs}u001A${bs}b${bs}n"}`,
    );
  });

  it('falls back to trimmed raw text for non-JSON bodies', () => {
    expect(canonicalizeLickBody('  not-json  ')).toBe('not-json');
  });

  it('signs the canonical body exactly like the .NET LICK signer for UTF-8 keys', () => {
    expect(signLickBody(BODY, TS, 'dev-lick-key')).toBe(
      '6bd5869a350e4b552a75aa1e6b658f95d3acfc585f5c3bb4eecfafe68be0cc07',
    );
  });

  it('decodes strict base64 key material before signing', () => {
    expect(decodeLickKey('cmF3LXNlY3JldA==').toString('utf8')).toBe('raw-secret');
    expect(signLickBody(BODY, TS, 'cmF3LXNlY3JldA==')).toBe(
      'a6deca70c2bc8844f703d800e785e61921953ce6ae258d072c11744229db8bfe',
    );
  });

  it('falls back to UTF-8 bytes for non-base64 key material', () => {
    expect(decodeLickKey('plain-secret!').toString('utf8')).toBe('plain-secret!');
  });

  it('emits the machine-caller headers expected by LickAuthenticationHandler', () => {
    const headers = lickHeadersForBody(BODY, 'dev-lick-key', 'mcp-fabric-proxy-server', TS);
    expect(headers['x-lick-ts']).toBe(TS);
    expect(headers['x-lick-agent']).toBe('mcp-fabric-proxy-server');
    expect(headers['x-lick-sig']).toBe(
      '6bd5869a350e4b552a75aa1e6b658f95d3acfc585f5c3bb4eecfafe68be0cc07',
    );
  });
});
