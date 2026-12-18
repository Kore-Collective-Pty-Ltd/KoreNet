export type Profile = { fullName: string; dateOfBirth: string; country: string; address: string; documentType: 'passport' | 'identity_card'; idNumber: string };
export type EvidenceKind = 'identity_front' | 'identity_back' | 'address' | 'selfie';
export type Evidence = { id: string; kind: EvidenceKind; contentType: string; bytes: number; sha256: string; capturedAt: string };
export type CaseRecord = {
  id: string; profile: Profile; status: string; revision: number; evidence: Evidence[];
  biometric: { status: string; provider: string | null; liveness?: boolean | null; faceMatch?: boolean | null;
    sessionId?: string | null; checkedAt?: string }; koreId: string | null; createdAt: string; expiresAt: string;
  legalHold?: { active: boolean; updatedAt: string | null };
  consent: { version: string; acceptedAt: string }; canReview: boolean;
  decision: { outcome: string; reason: string; reviewedAt: string; scope: string } | null;
};
export type CasePage = { items: CaseRecord[]; nextCursor: string | null };
export type Configuration = {
  configured: boolean; authority: string | null; clientId: string | null; scope: string | null;
  webRedirectUri: string | null; nativeRedirectUri: string; privacyNotice: string | null;
  noticeVersion: string | null; retentionDays: number | null; biometricVerification: string; koreIdIntegration: string;
  maxImageBytes: number;
};
export type AuditEvent = { id: string; eventType: string; timestampUtc: string; correlationId: string };

export type OperationsStatus = {
  mode: string; database: string; delivery: string; authentication: string;
  outbox: { pending: number; oldestPendingAt: string | null } | null;
  lastDeliveryAt: string | null; lastFailureAt: string | null; failureCode: string | null;
  fanOutTopics: string[]; downstreamConsumers: { name: string; state: string }[]; correlationId: string;
};