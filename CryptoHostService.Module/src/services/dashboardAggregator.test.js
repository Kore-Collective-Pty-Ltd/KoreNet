jest.mock('axios', () => ({ get: jest.fn() }));

const axios = require('axios');
const { getCoreModulesStatus } = require('./dashboardAggregator');

describe('CryptoHost dashboard aggregation', () => {
  beforeEach(() => {
    axios.get.mockReset();
  });

  it('probes public health without minting a privileged service token', async () => {
    axios.get.mockResolvedValue({ status: 200, data: { status: 'healthy' } });

    const result = await getCoreModulesStatus();

    expect(result.summary.online).toBe(10);
    expect(axios.get).toHaveBeenCalledTimes(10);
    for (const [, options] of axios.get.mock.calls) {
      expect(options.headers.Authorization).toBeUndefined();
      expect(options.headers['X-KoreNet-Client']).toBe('cryptohost-dashboard/v7.7.7');
    }
  });
});