import cfg from './tools.json';

describe('bank MCP tool contract', () => {
  it('exposes only read-only GET-backed bank observability tools', () => {
    expect(cfg.service).toBe('bank');
    expect(cfg.errorTopic).toBe('korenet-infrastructure-errors');
    expect(cfg.category).toBe('infra');
    expect(cfg.tools).toHaveLength(10);
    expect(new Set(cfg.tools.map((tool) => tool.name)).size).toBe(cfg.tools.length);
    expect(cfg.tools.every((tool) => tool.name.startsWith('bank_'))).toBe(true);
    expect(cfg.tools.every((tool) => tool.path.startsWith('/api/bank-dashboard/'))).toBe(true);
  });

  it('requires a bank code only for the scoped bank lookup', () => {
    const scopedTool = cfg.tools.find((tool) => tool.name === 'bank_getBank');
    expect(scopedTool?.params).toEqual([{ name: 'bank_code', in: 'path' }]);
    expect(cfg.tools.filter((tool) => tool.params.length > 0)).toEqual([scopedTool]);
  });
});