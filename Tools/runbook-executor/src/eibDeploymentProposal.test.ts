import { EIB_CREDENTIAL_SETTINGS, prepareEibDeploymentProposal } from './eibDeploymentProposal';

function inputs() {
  return {
    correlationId: '48218790-6d69-48b3-8352-9b102693509d',
    image: `korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:${'a'.repeat(64)}`,
    serviceAccount: 'test-eib-identity',
    secretProviderClass: 'test-eib-provider',
    serviceBusNamespace: 'test-eib.servicebus.windows.net',
    credentialReferences: Object.fromEntries(EIB_CREDENTIAL_SETTINGS.map((key) =>
      [key, { name: 'test-runtime', key }])),
  } as Parameters<typeof prepareEibDeploymentProposal>[0];
}

describe('EIB deployment proposal', () => {
  it('renders only the isolated workload and internal service without enabling execution', () => {
    const proposal = prepareEibDeploymentProposal(inputs());
    expect(proposal.registered).toBe(false);
    expect(proposal.executable).toBe(false);
    expect(proposal.executionAttempted).toBe(false);
    expect(proposal.correlationId).toBe(inputs().correlationId);
    expect(proposal.causationId).toBe(proposal.correlationId);
    expect(Number.isFinite(Date.parse(proposal.timestampUtc))).toBe(true);
    expect(proposal.eventType).toBe('eib.rollout.proposal.prepared');
    expect(proposal.resources.items.map((item) => item.metadata.name))
      .toEqual(['emirates-islamic-integration', 'emirates-islamic-integration']);
    expect(proposal.resources.items.map((item) => item.kind)).toEqual(['Deployment', 'Service']);
    expect(proposal.preservesExistingWorkloads).toHaveLength(2);
    expect(JSON.stringify(proposal)).not.toContain('ClusterRole');
    expect(JSON.stringify(proposal)).not.toContain('Ingress');
  });

  it.each(['eib-repair:local', 'korenetsacr.azurecr.io/emirates-islamic-bank-module:latest',
    `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`])('rejects an unapproved image shape: %s', (image) => {
    expect(() => prepareEibDeploymentProposal({ ...inputs(), image })).toThrow('immutable');
  });

  it('rejects inline values and unknown input fields', () => {
    const input = inputs();
    Object.assign(input.credentialReferences.EIB_WEBHOOK_SECRET, { value: 'test-only-inline' });
    expect(() => prepareEibDeploymentProposal(input)).toThrow('required fields');
    expect(() => prepareEibDeploymentProposal(Object.assign(inputs(), { namespace: 'korenet' })))
      .toThrow('required fields');
  });

  it('requires every credential reference and the managed namespace', () => {
    const input = inputs();
    Reflect.deleteProperty(input.credentialReferences, 'EIB_WEBHOOK_SECRET');
    expect(() => prepareEibDeploymentProposal(input)).toThrow('required fields');
    expect(() => prepareEibDeploymentProposal({ ...inputs(), serviceBusNamespace: 'localhost' }))
      .toThrow('managed');
  });

  it('rejects untraceable proposal input', () => {
    expect(() => prepareEibDeploymentProposal({ ...inputs(), correlationId: '' }))
      .toThrow('correlationId');
  });
});