"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.EIB_CREDENTIAL_SETTINGS = exports.EIB_DEPLOYMENT_NAME = exports.EIB_DEPLOYMENT_PROPOSAL_ID = void 0;
exports.prepareEibDeploymentProposal = prepareEibDeploymentProposal;
exports.EIB_DEPLOYMENT_PROPOSAL_ID = 'RB-EIB-INTEGRATION-ROLLOUT-001';
exports.EIB_DEPLOYMENT_NAME = 'emirates-islamic-integration';
exports.EIB_CREDENTIAL_SETTINGS = [
    'EIB_FLEXCUBE_ENDPOINT',
    'EIB_FLEXCUBE_API_KEY',
    'EIB_PAYMENT_ENDPOINT',
    'EIB_PAYMENT_API_KEY',
    'EIB_WEBHOOK_SECRET',
    'JWT__SecretKey',
    'ConnectionStrings__Redis',
];
function exactKeys(value, expected, label) {
    const keys = Object.keys(value).sort();
    if (JSON.stringify(keys) !== JSON.stringify([...expected].sort())) {
        throw new Error(`${label} must contain only the required fields`);
    }
}
function resourceName(value, label) {
    if (typeof value !== 'string' || value.length > 63
        || !/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(value)) {
        throw new Error(`${label} must be a DNS label`);
    }
    return value;
}
function prepareEibDeploymentProposal(input) {
    exactKeys(input, ['correlationId', 'image', 'serviceAccount', 'secretProviderClass',
        'serviceBusNamespace', 'credentialReferences'], 'proposal input');
    if (!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(input.correlationId)) {
        throw new Error('A UUID correlationId is required');
    }
    if (!/^korenetsacr\.azurecr\.io\/emirates-islamic-bank-module@sha256:[a-f0-9]{64}$/.test(input.image)) {
        throw new Error('An immutable EIB ACR repository digest is required');
    }
    const serviceAccount = resourceName(input.serviceAccount, 'serviceAccount');
    const secretProviderClass = resourceName(input.secretProviderClass, 'secretProviderClass');
    if (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.servicebus\.windows\.net$/.test(input.serviceBusNamespace)) {
        throw new Error('A managed Service Bus namespace FQDN is required');
    }
    exactKeys(input.credentialReferences, exports.EIB_CREDENTIAL_SETTINGS, 'credential references');
    const env = exports.EIB_CREDENTIAL_SETTINGS.map((name) => {
        const reference = input.credentialReferences[name];
        if (!reference || typeof reference !== 'object') {
            throw new Error('Every credential must use an existing Secret reference');
        }
        exactKeys(reference, ['name', 'key'], 'credential reference');
        resourceName(reference.name, 'Secret name');
        if (typeof reference.key !== 'string' || reference.key.length > 253
            || !/^[A-Za-z0-9._-]+$/.test(reference.key)) {
            throw new Error('Secret key names must be valid Kubernetes data keys');
        }
        return { name, valueFrom: { secretKeyRef: { ...reference, optional: false } } };
    });
    const metadata = { name: exports.EIB_DEPLOYMENT_NAME, namespace: 'default' };
    const labels = { app: exports.EIB_DEPLOYMENT_NAME };
    const resources = {
        apiVersion: 'v1', kind: 'List', items: [
            {
                apiVersion: 'apps/v1', kind: 'Deployment', metadata,
                spec: {
                    replicas: 2,
                    selector: { matchLabels: labels },
                    strategy: { type: 'RollingUpdate', rollingUpdate: { maxSurge: 1, maxUnavailable: 0 } },
                    template: {
                        metadata: { labels: { ...labels, 'azure.workload.identity/use': 'true' } },
                        spec: {
                            serviceAccountName: serviceAccount,
                            securityContext: { runAsNonRoot: true, runAsUser: 1654, runAsGroup: 1654,
                                fsGroup: 1654, seccompProfile: { type: 'RuntimeDefault' } },
                            containers: [{
                                    name: exports.EIB_DEPLOYMENT_NAME, image: input.image,
                                    ports: [{ name: 'http', containerPort: 8080 }],
                                    env: [...env, { name: 'SERVICE_BUS_NAMESPACE_FQDN', value: input.serviceBusNamespace }],
                                    securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true,
                                        capabilities: { drop: ['ALL'] } },
                                    resources: { requests: { cpu: '100m', memory: '256Mi' }, limits: { cpu: '1', memory: '768Mi' } },
                                    startupProbe: { httpGet: { path: '/health', port: 'http' }, periodSeconds: 5, failureThreshold: 36 },
                                    livenessProbe: { httpGet: { path: '/health', port: 'http' }, periodSeconds: 20 },
                                    readinessProbe: { httpGet: { path: '/readyz', port: 'http' }, periodSeconds: 10 },
                                    volumeMounts: [{ name: 'tmp', mountPath: '/tmp' },
                                        { name: 'runtime-credentials', mountPath: '/mnt/eib-runtime', readOnly: true }],
                                }],
                            volumes: [{ name: 'tmp', emptyDir: { medium: 'Memory', sizeLimit: '64Mi' } },
                                { name: 'runtime-credentials', csi: { driver: 'secrets-store.csi.k8s.io', readOnly: true,
                                        volumeAttributes: { secretProviderClass } } }],
                        },
                    },
                },
            },
            {
                apiVersion: 'v1', kind: 'Service', metadata,
                spec: { type: 'ClusterIP', selector: labels, ports: [{ name: 'http', port: 8080, targetPort: 'http' }] },
            },
        ],
    };
    return {
        correlationId: input.correlationId,
        causationId: input.correlationId,
        timestampUtc: new Date().toISOString(),
        eventType: 'eib.rollout.proposal.prepared',
        runbookId: exports.EIB_DEPLOYMENT_PROPOSAL_ID,
        status: 'PROPOSAL_ONLY_NOT_REGISTERED',
        registered: false,
        executable: false,
        resources,
        preservesExistingWorkloads: ['default/emirates-islamic-bank-module',
            'korenet/korenet-akskoreneet-emirates-islamic-bank-module'],
        requiredReview: ['runtime references and bank-issued API contract',
            'service owner and immutable image provenance', 'existing executor authority and namespace RBAC',
            'server-side dry-run, PNR, bound approval, confirmation and rollback'],
        executionAttempted: false,
        bankAuthenticationVerified: false,
    };
}
//# sourceMappingURL=eibDeploymentProposal.js.map