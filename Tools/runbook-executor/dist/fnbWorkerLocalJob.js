"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_LOCAL_RUNNER_IMAGE = void 0;
exports.prepareFnbWorkerLocalJob = prepareFnbWorkerLocalJob;
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
exports.FNB_LOCAL_RUNNER_IMAGE = 'korenetsacr.azurecr.io/mcp/fnb-worker-local-runner@sha256:5fa1db6a662c4bd759e67194ac804c4547199a62875612dda3d589e935cd32d2';
const account = 'fnb-worker-local-runner';
const namespace = 'korenet';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const contract = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(),
    identityClientId: zod_1.z.string().uuid(),
    receiptKeyId: zod_1.z.string().regex(/^https:\/\/[a-z0-9-]+\.vault\.azure\.net\/keys\/[A-Za-z0-9-]+\/[a-f0-9]{32}$/),
    serviceBusNamespace: zod_1.z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/),
    pnrBaseUrl: zod_1.z.literal('https://pnr.korenet.cloud'),
}).strict();
function prepareFnbWorkerLocalJob(input) {
    const request = contract.parse(input);
    const name = `fnb-worker-${request.correlationId}`;
    const secretRef = (key) => ({ secretKeyRef: { name: `${account}-governance`, key, optional: false } });
    const job = {
        apiVersion: 'batch/v1', kind: 'Job',
        metadata: { name, namespace, annotations: { 'korenet.cloud/correlation-id': request.correlationId } },
        spec: {
            suspend: true, backoffLimit: 0, completions: 1, parallelism: 1, activeDeadlineSeconds: 900,
            template: {
                metadata: { labels: { 'app.kubernetes.io/name': account } },
                spec: {
                    serviceAccountName: account, automountServiceAccountToken: false, restartPolicy: 'Never',
                    terminationGracePeriodSeconds: 30,
                    securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, fsGroup: 1000,
                        seccompProfile: { type: 'RuntimeDefault' } },
                    containers: [{
                            name: account, image: exports.FNB_LOCAL_RUNNER_IMAGE, imagePullPolicy: 'Always',
                            command: ['node', '/app/dist/fnbWorkerLocalRunner.js'], args: [],
                            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true,
                                capabilities: { drop: ['ALL'] } },
                            resources: { requests: { cpu: '100m', memory: '128Mi' }, limits: { cpu: '500m', memory: '512Mi' } },
                            env: [
                                { name: 'EXECUTOR_TENANT_ID', value: tenantId },
                                { name: 'AZURE_TENANT_ID', value: tenantId },
                                { name: 'AZURE_CLIENT_ID', value: request.identityClientId },
                                { name: 'AZURE_FEDERATED_TOKEN_FILE', value: '/var/run/secrets/azure/tokens/azure-identity-token' },
                                { name: 'SERVICE_BUS_NAMESPACE_FQDN', value: request.serviceBusNamespace },
                                { name: 'KORENET_APPROVAL_NONCE_TABLE_ENDPOINT', value: 'https://koreconfigsa.table.core.windows.net' },
                                { name: 'KORENET_APPROVAL_NONCE_TABLE_NAME', value: 'RunbookApprovalNonces' },
                                { name: 'KORENET_APPROVAL_RECEIPT_KEY_ID', value: request.receiptKeyId },
                                { name: 'PNR_PREFLIGHT_URL', value: request.pnrBaseUrl },
                                { name: 'PNR_PREFLIGHT_DISABLED', value: 'false' },
                                { name: 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON', valueFrom: secretRef('registry-json') },
                                { name: 'TEAMS_WEBHOOK_URL', valueFrom: secretRef('TEAMS_WEBHOOK_URL') },
                                { name: 'PNR_PREFLIGHT_TOKEN', valueFrom: secretRef('PNR_PREFLIGHT_TOKEN') },
                                { name: 'PNR_INGRESS_BEARER', valueFrom: secretRef('PNR_INGRESS_BEARER') },
                            ],
                            volumeMounts: [
                                { name: 'tmp', mountPath: '/tmp' },
                                { name: 'kube-api', mountPath: '/var/run/secrets/kubernetes.io/serviceaccount', readOnly: true },
                                { name: 'azure-token', mountPath: '/var/run/secrets/azure/tokens', readOnly: true },
                                { name: 'approval', mountPath: '/var/run/fnb-worker-approval', readOnly: true },
                            ],
                        }],
                    volumes: [
                        { name: 'tmp', emptyDir: { medium: 'Memory', sizeLimit: '32Mi' } },
                        { name: 'kube-api', projected: { defaultMode: 288, sources: [
                                    { serviceAccountToken: { path: 'token', expirationSeconds: 3600 } },
                                    { configMap: { name: 'kube-root-ca.crt', items: [{ key: 'ca.crt', path: 'ca.crt' }] } },
                                    { downwardAPI: { items: [{ path: 'namespace', fieldRef: { apiVersion: 'v1', fieldPath: 'metadata.namespace' } }] } },
                                ] } },
                        { name: 'azure-token', projected: { defaultMode: 288, sources: [
                                    { serviceAccountToken: { path: 'azure-identity-token', expirationSeconds: 3600,
                                            audience: 'api://AzureADTokenExchange' } },
                                ] } },
                        { name: 'approval', secret: { secretName: `${name}-approval`, optional: false, defaultMode: 288,
                                items: [{ key: 'request.json', path: 'request.json' }] } },
                    ],
                },
            },
        },
    };
    return { context: 'aks-korenet-banks-southafricanorth', correlationId: request.correlationId,
        job, jobSha256: (0, approvalEnvelope_1.hashApprovalParameters)(job), executionAuthorized: false,
        requiredFederation: { tenantId, clientId: request.identityClientId,
            subject: `system:serviceaccount:${namespace}:${account}`, audience: 'api://AzureADTokenExchange' },
        prerequisites: { imagePublicationRequired: true, governanceSecretRequired: true,
            namedWorkerRbacRequired: true, separateBootstrapApprovalRequired: true,
            freshApprovalPacketRequired: true, governedUnsuspendRequired: true } };
}
//# sourceMappingURL=fnbWorkerLocalJob.js.map