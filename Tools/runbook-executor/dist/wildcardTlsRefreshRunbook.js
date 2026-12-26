"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.WILDCARD_TLS_REFRESH_RUNBOOK_ID = void 0;
exports.validateWildcardTlsRefreshParameters = validateWildcardTlsRefreshParameters;
exports.dispatchWildcardTlsRefreshRunbook = dispatchWildcardTlsRefreshRunbook;
const node_crypto_1 = require("node:crypto");
exports.WILDCARD_TLS_REFRESH_RUNBOOK_ID = 'RB-WILDCARD-TLS-REFRESH-001';
const REPOSITORY = 'Kore-Collective-Pty-Ltd/KoreNet';
const WORKFLOW = 'wildcard-tls-refresh-runbook.yml';
const EXPECTED_CERTIFICATE_SHA256 = 'fbe712b8674cddc98625790089e634ffc83f0bc5dc888fd68addec207a332c58';
const EXPECTED_NOT_AFTER = '2027-02-14T15:40:08Z';
const COMMIT = /^[a-f0-9]{40}$/;
function failure(message) {
    return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: message };
}
function base64Url(value) {
    return Buffer.from(value).toString('base64url');
}
function appJwt(appId, privateKey) {
    const now = Math.floor(Date.now() / 1000);
    const header = base64Url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
    const payload = base64Url(JSON.stringify({ exp: now + 540, iat: now - 60, iss: appId }));
    const signature = (0, node_crypto_1.sign)('RSA-SHA256', Buffer.from(`${header}.${payload}`), (0, node_crypto_1.createPrivateKey)(privateKey.replace(/\\n/g, '\n')));
    return `${header}.${payload}.${base64Url(signature)}`;
}
async function githubJson(path, token, init = {}) {
    const response = await fetch(`https://api.github.com${path}`, {
        ...init,
        headers: {
            Accept: 'application/vnd.github+json',
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
            'User-Agent': 'korenet-runbook-executor',
            'X-GitHub-Api-Version': '2022-11-28',
            ...(init.headers ?? {}),
        },
    });
    if (!response.ok)
        throw new Error(`GitHub API ${init.method ?? 'GET'} ${path} returned HTTP ${response.status}`);
    if (response.status === 204)
        return {};
    return await response.json();
}
async function installationToken() {
    const appId = process.env['GITHUB_APP_ID']?.trim() ?? '';
    const installationId = process.env['GITHUB_APP_INSTALLATION_ID']?.trim() ?? '';
    const privateKey = process.env['GITHUB_APP_PRIVATE_KEY'] ?? '';
    if (!/^\d+$/.test(appId) || !/^\d+$/.test(installationId) || !privateKey.trim()) {
        throw new Error('GitHub App credentials are required');
    }
    const response = await githubJson(`/app/installations/${installationId}/access_tokens`, appJwt(appId, privateKey), {
        method: 'POST',
        body: '{}',
    });
    if (typeof response['token'] !== 'string' || response['token'].length < 20) {
        throw new Error('GitHub installation token response was malformed');
    }
    return response['token'];
}
function validateWildcardTlsRefreshParameters(runbookId, parameters) {
    if (runbookId !== exports.WILDCARD_TLS_REFRESH_RUNBOOK_ID)
        return 'runbookId mismatch';
    if (typeof parameters['sourceCommit'] !== 'string' || !COMMIT.test(parameters['sourceCommit'])) {
        return 'sourceCommit must be a lowercase 40-character commit SHA';
    }
    if (parameters['expectedCertificateSha256'] !== EXPECTED_CERTIFICATE_SHA256) {
        return 'expectedCertificateSha256 does not identify the approved renewed certificate';
    }
    if (parameters['expectedNotAfter'] !== EXPECTED_NOT_AFTER) {
        return 'expectedNotAfter does not match the approved renewed certificate';
    }
    if (typeof parameters['operatorIdentity'] !== 'string' || parameters['operatorIdentity'].trim().length < 3) {
        return 'operatorIdentity is required';
    }
    if (typeof parameters['reason'] !== 'string' || parameters['reason'].trim().length < 10) {
        return 'reason is required';
    }
    const intent = parameters['executionIntentObject'];
    if (!intent || typeof intent !== 'object' || Array.isArray(intent))
        return 'executionIntentObject is required';
    const object = intent;
    if (object['runbookId'] !== exports.WILDCARD_TLS_REFRESH_RUNBOOK_ID)
        return 'executionIntentObject.runbookId mismatch';
    if (object['requestedAction'] !== 'REFRESH_WILDCARD_TLS_EVERYWHERE')
        return 'executionIntentObject.requestedAction mismatch';
    if (object['financialExecution'] !== false)
        return 'executionIntentObject.financialExecution must be false';
    return undefined;
}
async function dispatchWildcardTlsRefreshRunbook(correlationId, runbookId, parameters) {
    const validationError = validateWildcardTlsRefreshParameters(runbookId, parameters);
    if (validationError)
        return failure(validationError);
    if (parameters['execute'] !== true) {
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: JSON.stringify({
                status: 'DRY_RUN', runbookId, correlationId,
                sourceCommit: parameters['sourceCommit'],
                expectedCertificateSha256: parameters['expectedCertificateSha256'],
                targetSecrets: ['wildcardcloudcert', 'wildcardcloudcert-fullchain'],
            }),
            stderrTail: '',
        };
    }
    try {
        const token = await installationToken();
        const ref = await githubJson(`/repos/${REPOSITORY}/git/ref/heads/main`, token);
        const currentMain = ref['object']?.['sha'];
        if (currentMain !== parameters['sourceCommit'])
            throw new Error('sourceCommit is not current main');
        const displayTitle = `Wildcard TLS refresh ${correlationId}`;
        await githubJson(`/repos/${REPOSITORY}/actions/workflows/${WORKFLOW}/dispatches`, token, {
            method: 'POST',
            body: JSON.stringify({
                ref: 'main',
                inputs: {
                    sourceCommit: parameters['sourceCommit'],
                    expectedCertificateSha256: parameters['expectedCertificateSha256'],
                    expectedNotAfter: parameters['expectedNotAfter'],
                    correlationId,
                    operatorIdentity: parameters['operatorIdentity'],
                    reason: parameters['reason'],
                },
            }),
        });
        const deadline = Date.now() + 20 * 60 * 1000;
        while (Date.now() < deadline) {
            const response = await githubJson(`/repos/${REPOSITORY}/actions/workflows/${WORKFLOW}/runs?event=workflow_dispatch&per_page=20`, token);
            const runs = Array.isArray(response['workflow_runs']) ? response['workflow_runs'] : [];
            const run = runs.find((candidate) => candidate['display_title'] === displayTitle);
            if (run?.['status'] === 'completed') {
                if (run['conclusion'] !== 'success')
                    throw new Error(`TLS refresh workflow concluded ${String(run['conclusion'])}`);
                return {
                    status: 'COMPLETED', exitCode: 0, stderrTail: '',
                    stdoutTail: JSON.stringify({ status: 'COMPLETED', runbookId, correlationId, workflowRunId: run['id'], workflowUrl: run['html_url'] }),
                };
            }
            await new Promise((resolve) => setTimeout(resolve, 5000));
        }
        throw new Error('TLS refresh workflow timed out');
    }
    catch (error) {
        return failure(error instanceof Error ? error.message : String(error));
    }
}
//# sourceMappingURL=wildcardTlsRefreshRunbook.js.map