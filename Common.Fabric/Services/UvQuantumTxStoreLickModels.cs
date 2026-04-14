using System;
using System.Collections.Generic;

namespace Common.Fabric.Services;


// ======================================================
// Shared Result Models for UV Pipeline, Quantum Handshake, Transaction Store, LICK Variants
// Used by all orchestrators globally - v7.7.7
// ======================================================

public record UvTransitionResult(string TransitionId, string EntityId, string FromState, string ToState,
    bool Success, DateTime Timestamp, string LickSignature);

public record UvPipelineResult(string PipelineId, string EntityId, int TransitionsCompleted,
    bool FullySettled, DateTime Timestamp, string LickSignature, IReadOnlyList<string> Transitions);

public record QuantumHandshakeResult(string HandshakeId, string OperationId, int Acks, int TotalNodes,
    int Threshold, bool ThresholdMet, DateTime Timestamp, string LickSignature, IReadOnlyList<string> NodeResults);

public record TransactionStoreQueryResult(string Uetr, bool Found, string CoreStatus, string KoreStatus,
    DateTime Timestamp, string LickSignature);

public record LickVariantSigningResult(string SigningId, string OperationId, int VariantsSigned, int TotalVariants,
    bool AllSigned, DateTime Timestamp, string MasterSignature, IReadOnlyDictionary<string, string> VariantSignatures);

public record ComprehensiveOrchestrationResult(
    string OrchestrationId, string EntityId, string Actor,
    int CompletedPhases, int TotalPhases, bool AllPhasesComplete,
    bool SovereignOverride, bool GodMode,
    TimeSpan Duration, DateTime CompletedAt,
    string MasterSignature, IReadOnlyList<string> PhaseResults);

