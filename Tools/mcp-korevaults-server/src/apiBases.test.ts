import { resolveVaultApiBases } from './apiBases';

describe('resolveVaultApiBases', () => {
  it('overrides the vault-manager backend without moving the KoreNet API', () => {
    expect(resolveVaultApiBases({
      KORENET_API_URL: 'https://api.example/',
      KOREVAULTS_MANAGER_API_URL: 'https://manager.example/',
    })).toEqual({ api: 'https://api.example', manager: 'https://manager.example' });
  });

  it('keeps a single backend when no override is set', () => {
    expect(resolveVaultApiBases({
      KORENET_API_URL: 'https://api.example',
      KOREVAULTS_MANAGER_API_URL: '',
    })).toEqual({ api: 'https://api.example', manager: 'https://api.example' });
  });
});
