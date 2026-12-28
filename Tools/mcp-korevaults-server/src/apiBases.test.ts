import { resolveVaultApiBases } from './apiBases';

describe('resolveVaultApiBases', () => {
  it('routes vault-manager reads to the override without moving balance reads', () => {
    expect(resolveVaultApiBases({
      KORENET_API_URL: 'https://api.example/',
      KOREVAULTS_MANAGER_API_URL: 'https://manager.example/',
    })).toEqual({ balance: 'https://api.example', manager: 'https://manager.example' });
  });

  it('keeps a single backend when no override is set', () => {
    expect(resolveVaultApiBases({
      KORENET_API_URL: 'https://api.example',
      KOREVAULTS_MANAGER_API_URL: '',
    })).toEqual({ balance: 'https://api.example', manager: 'https://api.example' });
  });
});
