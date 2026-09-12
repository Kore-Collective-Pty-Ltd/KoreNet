import config from './tools.json';

describe('KoreOps routing contract', () => {
  it('carries slash-containing KoreIDs as query parameters', () => {
    const tool = config.tools.find((candidate) => candidate.name === 'koreops_searchByKoreId');
    expect(tool?.path).toBe('/api/v1/koreops/uetr/search-by-kore-id');
    expect(tool?.params).toEqual([{ name: 'koreId', in: 'query' }]);
    const reference = 'KORE-TXN-01132628/BCB6-8FDD';
    const query = new URLSearchParams({ koreId: reference });
    expect(query.toString()).toContain('%2F');
    expect(new URLSearchParams(query.toString()).get('koreId')).toBe(reference);
  });

  it('targets only the dedicated internal backend', () => {
    expect(config.baseDefault).toBe('http://koreops-readonly.korenet-copilot.svc.cluster.local:8080');
  });
});