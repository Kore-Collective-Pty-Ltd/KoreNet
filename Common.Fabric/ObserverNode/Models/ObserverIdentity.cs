// ObserverIdentity.cs
// Observer Node evidence tier — identity and provenance classification.
// The observer NEVER creates evidence: it records observations of externally
// originated facts and carries the provenance classification that keeps those
// observations distinct from agent self-reports.

using System;
using System.Collections.Generic;

namespace Common.Fabric.ObserverNode.Models;

/// <summary>
/// Provenance classification of an observation — the dimension that keeps
/// observer evidence distinct from agent self-reports. Three KoreNet-hosted
/// components (agent, observer, ledger worker) reading the same internal
/// record are NOT three independent confirmations: records sharing a
/// provenance class cannot corroborate one another.
/// </summary>
public enum ProvenanceClass
{
    /// <summary>
    /// Asserted by the external institution itself — a statement line,
    /// status message or clearing outcome received over a bank-controlled
    /// channel. The only class that carries external authority.
    /// </summary>
    BankOriginated,

    /// <summary>
    /// Recorded by an observer node watching the institution or rail from
    /// outside the KoreNet agent/ledger stack. Independent of both the bank
    /// assertion and the internal projection.
    /// </summary>
    IndependentObserver,

    /// <summary>
    /// A KoreNet internal view of external reality — ledger postings,
    /// reconciled state, derived positions. A projection of evidence, never
    /// independent evidence itself.
    /// </summary>
    InternalProjection,

    /// <summary>
    /// An agent reporting its own action or observation. Never counts as
    /// independent corroboration — self-report is the weakest class.
    /// </summary>
    AgentSelfReport,
}

/// <summary>
/// Proof that an observer node is who it claims to be and was operating
/// under attestation at a point in time. The attestation is a reference to
/// evidence (<see cref="EvidenceRef"/>) — never the evidence artifact itself.
/// </summary>
/// <param name="AttestedAtUtc">When the attestation was produced (UTC).</param>
/// <param name="Mechanism">
/// How the attestation was produced — e.g. "mtls-workload-identity",
/// "tpm-quote", "signed-enrollment-record".
/// </param>
/// <param name="EvidenceRef">
/// Pointer to the stored attestation artifact (seal ref, certificate
/// fingerprint, quote hash). Never inline key material.
/// </param>
public sealed record ObserverAttestation(
    DateTimeOffset AttestedAtUtc,
    string Mechanism,
    string EvidenceRef);

/// <summary>
/// Scope an observer node watches — a bank/jurisdiction pairing with an
/// optional channel restriction. Observers start and stop per scope.
/// </summary>
/// <param name="Institution">
/// Institution identifier the scope covers (bank code, BIC, or internal
/// institution id).
/// </param>
/// <param name="Jurisdiction">ISO jurisdiction the scope is bound to, if constrained.</param>
/// <param name="Channels">
/// Optional restriction to specific channels (e.g. "swift-mt",
/// "iso20022-pacs", "sftp-statement"). Null or empty means all channels in scope.
/// </param>
public sealed record ObservationScope(
    string Institution,
    string? Jurisdiction = null,
    IReadOnlyList<string>? Channels = null)
{
    /// <summary>Whether an observation on the given channel falls inside this scope.</summary>
    public bool CoversChannel(string channel) =>
        Channels is null || Channels.Count == 0 || Channels.Contains(channel, StringComparer.Ordinal);
}

/// <summary>
/// Identity of an Observer Node — an independent evidence watcher in a
/// distinct tier from agent nodes. The identity binds a physical
/// <see cref="NodeId"/> inside a <see cref="TrustDomain"/> to the
/// <see cref="InstitutionScope"/> it watches, plus references to its
/// service and endpoint identities (Key Vault / Workload Identity
/// references — never inline credentials).
/// </summary>
/// <param name="ObserverId">Stable logical identifier of this observer.</param>
/// <param name="NodeId">
/// Identifier of the physical/runtime node the observer runs on. Required —
/// an observation without a node cannot be attributed.
/// </param>
/// <param name="InstitutionScope">
/// The bank/jurisdiction the observer watches (e.g. "CEKOSKBX/SK",
/// "SBZAZAJJ/ZA").
/// </param>
/// <param name="TrustDomain">
/// Trust domain the node is enrolled in. Required — provenance is only
/// meaningful inside a declared trust boundary.
/// </param>
/// <param name="Attestation">
/// Attestation under which the node is currently operating, if enrolled.
/// </param>
/// <param name="ServiceIdentityRef">
/// Reference to the observer's service identity (Workload Identity / Key
/// Vault reference). Never inline.
/// </param>
/// <param name="EndpointIdentityRef">
/// Reference to the observer's endpoint identity (certificate / mTLS
/// reference). Never inline.
/// </param>
public sealed record ObserverIdentity(
    string ObserverId,
    string NodeId,
    string InstitutionScope,
    string TrustDomain,
    ObserverAttestation? Attestation,
    string ServiceIdentityRef,
    string EndpointIdentityRef)
{
    /// <summary>
    /// Validates the identity. An observer without a <see cref="NodeId"/> or
    /// <see cref="TrustDomain"/> cannot attribute observations and fails
    /// validation — observer hosts must refuse to start on an invalid
    /// identity (fail-closed).
    /// </summary>
    /// <returns>Validation errors; empty when the identity is valid.</returns>
    public IReadOnlyList<string> Validate()
    {
        var errors = new List<string>();
        if (string.IsNullOrWhiteSpace(ObserverId))
            errors.Add("ObserverId is required.");
        if (string.IsNullOrWhiteSpace(NodeId))
            errors.Add("NodeId is required — observations cannot be attributed to a node.");
        if (string.IsNullOrWhiteSpace(TrustDomain))
            errors.Add("TrustDomain is required — provenance needs a declared trust boundary.");
        if (string.IsNullOrWhiteSpace(InstitutionScope))
            errors.Add("InstitutionScope is required — an observer must declare what it watches.");
        if (Attestation is not null)
        {
            if (string.IsNullOrWhiteSpace(Attestation.Mechanism))
                errors.Add("Attestation.Mechanism is required when an attestation is present.");
            if (string.IsNullOrWhiteSpace(Attestation.EvidenceRef))
                errors.Add("Attestation.EvidenceRef is required when an attestation is present.");
        }
        return errors;
    }

    /// <summary>Whether <see cref="Validate"/> reports no errors.</summary>
    public bool IsValid => Validate().Count == 0;

    /// <summary>
    /// Throws <see cref="ArgumentException"/> when the identity is invalid.
    /// Hosts call this at startup so an unattributable observer never runs.
    /// </summary>
    public void EnsureValid()
    {
        var errors = Validate();
        if (errors.Count > 0)
            throw new ArgumentException(
                $"ObserverIdentity '{ObserverId}' is invalid: {string.Join("; ", errors)}",
                nameof(ObserverId));
    }
}
