import fs from 'node:fs';
import path from 'node:path';

const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

describe('structured MCP tool errors', () => {
  test('authority provenance errors are returned instead of thrown', () => {
    expect(source).toContain("eventType: 'authority.provenance.query.failed'");
    expect(source).toContain("errorCode: 'AUTHORITY_PROVENANCE_QUERY_FAILED'");
    expect(source).toContain('isError: true');
    expect(source).not.toContain('throw new Error(`Authority provenance query failed: ${message}`)');
  });

  test('tool annotations distinguish read-only and destructive operations', () => {
    expect(source).toMatch(/runbooks_getAuthorityProvenance[\s\S]*?readOnlyHint: true[\s\S]*?destructiveHint: false/);
    expect(source).toMatch(/runbooks_execute[\s\S]*?readOnlyHint: false[\s\S]*?destructiveHint: true/);
  });

  test('HTTP transport failures return JSON-RPC errors', () => {
    expect(source).toContain("jsonrpc: '2.0'");
    expect(source).toContain("error: { code: -32603, message: 'Internal error'");
    expect(source).not.toContain('next(err);');
  });
});