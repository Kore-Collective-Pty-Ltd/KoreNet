"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.sanitizedPcfSchemaDiagnostic = sanitizedPcfSchemaDiagnostic;
exports.retainPcfFailureDiagnostic = retainPcfFailureDiagnostic;
exports.sanitizedRunbookReason = sanitizedRunbookReason;
const PCF_ERROR_TYPES = new Set([
    'ValidationError', 'ClientAuthenticationError', 'CredentialUnavailableError',
    'Error', 'OperationalError', 'InterfaceError', 'ProgrammingError', 'DataError',
    'IntegrityError', 'NotSupportedError', 'InternalError', 'ImportError',
    'ModuleNotFoundError', 'FileNotFoundError', 'TimeoutError', 'OSError',
    'PermissionError', 'UnicodeDecodeError', 'JSONDecodeError',
    'RuntimeError',
]);
function sanitizedPcfSchemaDiagnostic(stdoutTail, correlationId) {
    try {
        const payload = JSON.parse(stdoutTail);
        if (payload === null || typeof payload !== 'object' || Array.isArray(payload)) {
            return { diagnosticStatus: 'UNAVAILABLE' };
        }
        const parsed = payload;
        if (parsed['runbookId'] !== 'RB-PCF-STATE-SCHEMA-PREPARE-001'
            || parsed['correlationId'] !== correlationId
            || !['COMPLETED', 'FAILED'].includes(String(parsed['status']))) {
            return { diagnosticStatus: 'UNAVAILABLE' };
        }
        const diagnostic = {
            diagnosticStatus: 'AVAILABLE',
            scriptStatus: String(parsed['status']),
        };
        if (typeof parsed['errorType'] === 'string') {
            diagnostic['errorType'] = PCF_ERROR_TYPES.has(parsed['errorType'])
                ? parsed['errorType'] : 'UNCLASSIFIED';
        }
        if (typeof parsed['sqlState'] === 'string' && /^[A-Z0-9]{5}$/.test(parsed['sqlState'])) {
            diagnostic['sqlState'] = parsed['sqlState'];
        }
        if (parsed['mode'] === 'DRY_RUN' || parsed['mode'] === 'EXECUTE') {
            diagnostic['mode'] = parsed['mode'];
        }
        for (const field of ['schemaPrepared', 'requiresStateReconciliation']) {
            if (typeof parsed[field] === 'boolean')
                diagnostic[field] = parsed[field];
        }
        const reasonCodes = {
            'PCF schema preparation permissions are missing': 'SQL_SCHEMA_PERMISSIONS_MISSING',
            'PCF preparation database identity mismatch': 'SQL_DATABASE_IDENTITY_MISMATCH',
            'Bundled PCF schema hash mismatch': 'SCHEMA_ARTIFACT_HASH_MISMATCH',
            'PCF state schema columns are missing or incompatible': 'SQL_SCHEMA_SHAPE_MISMATCH',
        };
        if (typeof parsed['reason'] === 'string' && Object.hasOwn(reasonCodes, parsed['reason'])) {
            diagnostic['reasonCode'] = reasonCodes[parsed['reason']];
        }
        return diagnostic;
    }
    catch {
        return { diagnosticStatus: 'UNAVAILABLE' };
    }
}
async function retainPcfFailureDiagnostic(store, tenantId, correlationId, dispatched) {
    let errorType = 'diagnostic-unavailable';
    try {
        const payload = JSON.parse(dispatched.stdoutTail);
        if (payload !== null && typeof payload === 'object' && 'errorType' in payload
            && typeof payload.errorType === 'string' && PCF_ERROR_TYPES.has(payload.errorType)) {
            errorType = payload.errorType;
        }
    }
    catch {
        errorType = 'diagnostic-unavailable';
    }
    return store.putArtifact(tenantId, correlationId, 'pcf-schema.failure-diagnostic.json', Buffer.from(JSON.stringify({
        status: dispatched.status === 'FAILED' ? 'FAILED' : 'UNKNOWN',
        exitCode: Number.isSafeInteger(dispatched.exitCode) ? dispatched.exitCode : null,
        errorType,
        ...(sanitizedPcfSchemaDiagnostic(dispatched.stdoutTail, correlationId)['diagnosticStatus'] === 'AVAILABLE'
            ? { diagnostic: sanitizedPcfSchemaDiagnostic(dispatched.stdoutTail, correlationId) } : {}),
    })));
}
function sanitizedRunbookReason(stdoutTail) {
    try {
        const payload = JSON.parse(stdoutTail);
        if (typeof payload['reason'] !== 'string')
            return 'diagnostic-unavailable';
        return payload['reason'].replace(/[\u0000-\u001f\u007f]/g, ' ').slice(0, 500);
    }
    catch {
        return 'diagnostic-unavailable';
    }
}
//# sourceMappingURL=runbookDiagnostic.js.map