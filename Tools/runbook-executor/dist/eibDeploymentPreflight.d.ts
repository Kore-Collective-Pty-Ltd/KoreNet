import { z } from 'zod';
import { EIB_CREDENTIAL_SETTINGS, EibDeploymentInputs } from './eibDeploymentProposal';
declare const serviceAccountSchema: z.ZodObject<{
    apiVersion: z.ZodLiteral<"v1">;
    kind: z.ZodLiteral<"ServiceAccount">;
    metadata: z.ZodObject<{
        name: z.ZodString;
        namespace: z.ZodString;
        annotations: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodString>>;
        labels: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodString>>;
    }, "strip", z.ZodTypeAny, {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    }, {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    }>;
}, "strict", z.ZodTypeAny, {
    apiVersion: "v1";
    kind: "ServiceAccount";
    metadata: {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    };
}, {
    apiVersion: "v1";
    kind: "ServiceAccount";
    metadata: {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    };
}>;
declare const providerSchema: z.ZodObject<{
    apiVersion: z.ZodLiteral<"secrets-store.csi.x-k8s.io/v1">;
    kind: z.ZodLiteral<"SecretProviderClass">;
    metadata: z.ZodObject<{
        name: z.ZodString;
        namespace: z.ZodString;
        annotations: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodString>>;
        labels: z.ZodOptional<z.ZodRecord<z.ZodString, z.ZodString>>;
    }, "strip", z.ZodTypeAny, {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    }, {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    }>;
    spec: z.ZodObject<{
        provider: z.ZodString;
        parameters: z.ZodObject<{
            clientID: z.ZodOptional<z.ZodString>;
            tenantId: z.ZodOptional<z.ZodString>;
            keyvaultName: z.ZodString;
            objects: z.ZodString;
            usePodIdentity: z.ZodOptional<z.ZodString>;
            useVMManagedIdentity: z.ZodOptional<z.ZodString>;
            userAssignedIdentityID: z.ZodOptional<z.ZodString>;
            useWorkloadIdentity: z.ZodOptional<z.ZodString>;
            cloudName: z.ZodOptional<z.ZodString>;
        }, "strict", z.ZodTypeAny, {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        }, {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        }>;
        secretObjects: z.ZodOptional<z.ZodArray<z.ZodObject<{
            secretName: z.ZodString;
            type: z.ZodLiteral<"Opaque">;
            data: z.ZodArray<z.ZodObject<{
                key: z.ZodString;
                objectName: z.ZodString;
            }, "strict", z.ZodTypeAny, {
                key: string;
                objectName: string;
            }, {
                key: string;
                objectName: string;
            }>, "many">;
        }, "strict", z.ZodTypeAny, {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }, {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }>, "many">>;
    }, "strict", z.ZodTypeAny, {
        parameters: {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        };
        provider: string;
        secretObjects?: {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }[] | undefined;
    }, {
        parameters: {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        };
        provider: string;
        secretObjects?: {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }[] | undefined;
    }>;
}, "strict", z.ZodTypeAny, {
    apiVersion: "secrets-store.csi.x-k8s.io/v1";
    kind: "SecretProviderClass";
    metadata: {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    };
    spec: {
        parameters: {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        };
        provider: string;
        secretObjects?: {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }[] | undefined;
    };
}, {
    apiVersion: "secrets-store.csi.x-k8s.io/v1";
    kind: "SecretProviderClass";
    metadata: {
        name: string;
        namespace: string;
        annotations?: Record<string, string> | undefined;
        labels?: Record<string, string> | undefined;
    };
    spec: {
        parameters: {
            keyvaultName: string;
            objects: string;
            tenantId?: string | undefined;
            clientID?: string | undefined;
            usePodIdentity?: string | undefined;
            useVMManagedIdentity?: string | undefined;
            userAssignedIdentityID?: string | undefined;
            useWorkloadIdentity?: string | undefined;
            cloudName?: string | undefined;
        };
        provider: string;
        secretObjects?: {
            data: {
                key: string;
                objectName: string;
            }[];
            type: "Opaque";
            secretName: string;
        }[] | undefined;
    };
}>;
export type EibServiceAccountMetadata = z.infer<typeof serviceAccountSchema>;
export type EibSecretProviderClassMetadata = z.infer<typeof providerSchema>;
export type EibMetadataFindingCode = 'INPUT_INVALID' | 'SERVICE_ACCOUNT_METADATA_INVALID' | 'SPC_METADATA_INVALID' | 'SERVICE_ACCOUNT_REFERENCE_MISMATCH' | 'SPC_REFERENCE_MISMATCH' | 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID' | 'WORKLOAD_IDENTITY_CLIENT_ID_MISMATCH' | 'TENANT_MISMATCH' | 'AZURE_PROVIDER_REQUIRED' | 'LEGACY_OR_UNSUPPORTED_IDENTITY' | 'CSI_OBJECTS_INVALID' | 'CSI_OBJECT_DECLARATION_DUPLICATE' | 'CSI_SYNC_MAPPING_DUPLICATE' | 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED' | 'CSI_OBJECT_DECLARATION_MISSING' | 'CSI_CREDENTIAL_OBJECT_TYPE_UNSUPPORTED';
export type EibMetadataFinding = Readonly<{
    code: EibMetadataFindingCode;
    setting?: typeof EIB_CREDENTIAL_SETTINGS[number];
}>;
export declare function validateEibDeploymentPreflight(input: EibDeploymentInputs, serviceAccount: EibServiceAccountMetadata, secretProviderClass: EibSecretProviderClassMetadata): {
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    eventType: string;
    status: "METADATA_REFERENCES_VERIFIED" | "NOT_VERIFIED";
    metadataReferencesVerified: boolean;
    proposalOnly: true;
    registered: false;
    executable: false;
    executionAttempted: false;
    bankAuthenticationVerified: false;
    secretExistenceVerified: false;
    accessRightsVerified: false;
    bankConfigurationEnabledVerified: false;
    federationVerified: false;
    bankReadinessVerified: false;
    findings: Readonly<{
        code: EibMetadataFindingCode;
        setting?: (typeof EIB_CREDENTIAL_SETTINGS)[number];
    }>[];
};
export {};
//# sourceMappingURL=eibDeploymentPreflight.d.ts.map