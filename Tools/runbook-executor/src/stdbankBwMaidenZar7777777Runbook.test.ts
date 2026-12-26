import {
  executeStdbankBwMaidenR7_7m,
  STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
  StdbankBwMaidenConfig,
  StdbankBwMaidenRequest,
} from './stdbankBwMaidenZar7777777Runbook';

const config: StdbankBwMaidenConfig = {
  apiBaseUrl: 'http://korenet-api.default.svc.cluster.local:8080',
  apiToken: 'test-token',
  allowedHosts: ['korenet-api.default.svc.cluster.local'],
  timeoutMs: 30000,
  jwtSigningKeyFile: '/not-used-with-test-token',
};

describe('executeStdbankBwMaidenR7_7m', () => {
  it('fails closed because the source treasury account was removed', async () => {
    const request: StdbankBwMaidenRequest = jest.fn();
    await expect(
      executeStdbankBwMaidenR7_7m({
        parameters: {
          sourceTreasuryAccountId: STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID,
        },
        correlationId: '3d2b1a90-6f5e-4c7d-9a8b-1e0f2c3d4b5a',
        config,
        request,
      }),
    ).rejects.toThrow('RETIRED: source treasury account removed');
    expect(request).not.toHaveBeenCalled();
  });
});
