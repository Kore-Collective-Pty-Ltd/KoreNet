using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// Identity and Mandate service implementation for institutional identity, dual control, and signing thresholds.
/// </summary>
public class IdentityMandateService : IIdentityMandateService
{
    private readonly ILogger<IdentityMandateService> _logger;
    private readonly IInstitutionalIdentityRepository _identityRepository;
    private readonly IAuditService _auditService;
    private readonly ISigningService _signingService;
    
    public IdentityMandateService(
        ILogger<IdentityMandateService> logger,
        IInstitutionalIdentityRepository identityRepository,
        IAuditService auditService,
        ISigningService signingService)
    {
        _logger = logger;
        _identityRepository = identityRepository;
        _auditService = auditService;
        _signingService = signingService;
    }
    
    public async Task<InstitutionalIdentity> CreateInstitutionAsync(CreateInstitutionRequest request)
    {
        _logger.LogInformation("Creating institution: {InstitutionCode} - {InstitutionName}", 
            request.InstitutionCode, request.InstitutionName);
        
        var institution = new InstitutionalIdentity
        {
            InstitutionCode = request.InstitutionCode,
            InstitutionName = request.InstitutionName,
            InstitutionType = request.InstitutionType,
            Lei = request.Lei,
            BicCode = request.BicCode,
            Jurisdiction = request.Jurisdiction,
            RegulatoryStatus = request.RegulatoryStatus,
            IsActive = true,
            IsSuspended = false,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = request.CreatedBy
        };
        
        var createdInstitution = await _identityRepository.CreateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.IDENTITY_CREATED,
            ActorId = request.CreatedBy,
            ActorName = request.CreatedBy,
            Description = $"Institution created: {institution.InstitutionCode}",
            NewValue = JsonSerializer.Serialize(new { institution.Id, institution.InstitutionCode, institution.InstitutionName })
        });
        
        _logger.LogInformation("Institution created: {InstitutionId}", createdInstitution.Id);
        
        return createdInstitution;
    }
    
    public async Task<InstitutionalIdentity?> GetInstitutionAsync(Guid institutionId)
    {
        return await _identityRepository.GetIdentityAsync(institutionId);
    }
    
    public async Task<InstitutionalIdentity?> GetInstitutionByCodeAsync(string institutionCode)
    {
        return await _identityRepository.GetIdentityByCodeAsync(institutionCode);
    }
    
    public async Task<List<InstitutionalIdentity>> GetActiveInstitutionsAsync()
    {
        return await _identityRepository.GetActiveIdentitiesAsync();
    }
    
    public async Task<InstitutionalIdentity> UpdateInstitutionAsync(Guid institutionId, UpdateInstitutionRequest request)
    {
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        if (request.InstitutionName != null) institution.InstitutionName = request.InstitutionName;
        if (request.InstitutionType != null) institution.InstitutionType = request.InstitutionType;
        if (request.Lei != null) institution.Lei = request.Lei;
        if (request.BicCode != null) institution.BicCode = request.BicCode;
        if (request.Jurisdiction != null) institution.Jurisdiction = request.Jurisdiction;
        if (request.RegulatoryStatus != null) institution.RegulatoryStatus = request.RegulatoryStatus;
        
        institution.ModifiedAtUtc = DateTime.UtcNow;
        institution.ModifiedBy = request.UpdatedBy;
        
        var updatedInstitution = await _identityRepository.UpdateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.IDENTITY_UPDATED,
            ActorId = request.UpdatedBy,
            ActorName = request.UpdatedBy,
            Description = $"Institution updated: {institution.InstitutionCode}"
        });
        
        return updatedInstitution;
    }
    
    public async Task<InstitutionalIdentity> SuspendInstitutionAsync(Guid institutionId, string suspendedBy, string reason)
    {
        _logger.LogWarning("Suspending institution {InstitutionId}: {Reason}", institutionId, reason);
        
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        institution.IsSuspended = true;
        institution.SuspensionReason = reason;
        institution.ModifiedAtUtc = DateTime.UtcNow;
        institution.ModifiedBy = suspendedBy;
        
        var updatedInstitution = await _identityRepository.UpdateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.IDENTITY_SUSPENDED,
            ActorId = suspendedBy,
            ActorName = suspendedBy,
            Description = $"Institution suspended: {institution.InstitutionCode} - {reason}"
        });
        
        return updatedInstitution;
    }
    
    public async Task<InstitutionalIdentity> ReactivateInstitutionAsync(Guid institutionId, string reactivatedBy)
    {
        _logger.LogInformation("Reactivating institution {InstitutionId}", institutionId);
        
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        institution.IsSuspended = false;
        institution.SuspensionReason = null;
        institution.ModifiedAtUtc = DateTime.UtcNow;
        institution.ModifiedBy = reactivatedBy;
        
        var updatedInstitution = await _identityRepository.UpdateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.IDENTITY_REACTIVATED,
            ActorId = reactivatedBy,
            ActorName = reactivatedBy,
            Description = $"Institution reactivated: {institution.InstitutionCode}"
        });
        
        return updatedInstitution;
    }
    
    public async Task<AuthorizedSignatory> AddSignatoryAsync(Guid institutionId, AddSignatoryRequest request)
    {
        _logger.LogInformation("Adding signatory {UserId} to institution {InstitutionId}", request.UserId, institutionId);
        
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        var signatory = new AuthorizedSignatory
        {
            InstitutionId = institutionId,
            UserId = request.UserId,
            UserName = request.UserName,
            Email = request.Email,
            Title = request.Title,
            Role = request.Role,
            SigningAuthority = request.SigningAuthority,
            SigningLimit = request.SigningLimit,
            IsActive = true,
            IsSuspended = false,
            EffectiveFrom = request.EffectiveFrom,
            EffectiveTo = request.EffectiveTo,
            PublicKeyFingerprint = request.PublicKeyFingerprint,
            LickPublicKey = request.LickPublicKey,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = request.AddedBy
        };
        
        var createdSignatory = await _identityRepository.AddSignatoryAsync(signatory);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.SIGNATORY_ADDED,
            ActorId = request.AddedBy,
            ActorName = request.AddedBy,
            Description = $"Signatory added: {request.UserName} ({request.Role}) to {institution.InstitutionCode}"
        });
        
        return createdSignatory;
    }
    
    public async Task<AuthorizedSignatory> UpdateSignatoryAsync(Guid signatoryId, UpdateSignatoryRequest request)
    {
        var signatory = await _identityRepository.GetSignatoryAsync(signatoryId);
        if (signatory == null)
        {
            throw new InvalidOperationException($"Signatory {signatoryId} not found");
        }
        
        if (request.Title != null) signatory.Title = request.Title;
        if (request.Role.HasValue) signatory.Role = request.Role.Value;
        if (request.SigningAuthority != null) signatory.SigningAuthority = request.SigningAuthority;
        if (request.SigningLimit.HasValue) signatory.SigningLimit = request.SigningLimit;
        if (request.EffectiveTo.HasValue) signatory.EffectiveTo = request.EffectiveTo;
        if (request.PublicKeyFingerprint != null) signatory.PublicKeyFingerprint = request.PublicKeyFingerprint;
        if (request.LickPublicKey != null) signatory.LickPublicKey = request.LickPublicKey;
        
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        signatory.ModifiedBy = request.UpdatedBy;
        
        var updatedSignatory = await _identityRepository.UpdateSignatoryAsync(signatory);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.SIGNATORY_UPDATED,
            ActorId = request.UpdatedBy,
            ActorName = request.UpdatedBy,
            Description = $"Signatory updated: {signatory.UserName}"
        });
        
        return updatedSignatory;
    }
    
    public async Task<AuthorizedSignatory> SuspendSignatoryAsync(Guid signatoryId, string suspendedBy, string reason)
    {
        _logger.LogWarning("Suspending signatory {SignatoryId}: {Reason}", signatoryId, reason);
        
        var signatory = await _identityRepository.GetSignatoryAsync(signatoryId);
        if (signatory == null)
        {
            throw new InvalidOperationException($"Signatory {signatoryId} not found");
        }
        
        signatory.IsSuspended = true;
        signatory.SuspensionReason = reason;
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        signatory.ModifiedBy = suspendedBy;
        
        var updatedSignatory = await _identityRepository.UpdateSignatoryAsync(signatory);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.SIGNATORY_SUSPENDED,
            ActorId = suspendedBy,
            ActorName = suspendedBy,
            Description = $"Signatory suspended: {signatory.UserName} - {reason}"
        });
        
        return updatedSignatory;
    }
    
    public async Task<AuthorizedSignatory> ReactivateSignatoryAsync(Guid signatoryId, string reactivatedBy)
    {
        var signatory = await _identityRepository.GetSignatoryAsync(signatoryId);
        if (signatory == null)
        {
            throw new InvalidOperationException($"Signatory {signatoryId} not found");
        }
        
        signatory.IsSuspended = false;
        signatory.SuspensionReason = null;
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        signatory.ModifiedBy = reactivatedBy;
        
        var updatedSignatory = await _identityRepository.UpdateSignatoryAsync(signatory);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.SIGNATORY_REACTIVATED,
            ActorId = reactivatedBy,
            ActorName = reactivatedBy,
            Description = $"Signatory reactivated: {signatory.UserName}"
        });
        
        return updatedSignatory;
    }
    
    public async Task<List<AuthorizedSignatory>> GetSignatoriesAsync(Guid institutionId)
    {
        return await _identityRepository.GetSignatoriesForInstitutionAsync(institutionId);
    }
    
    public async Task<SigningMandate> CreateMandateAsync(Guid institutionId, CreateMandateRequest request)
    {
        _logger.LogInformation("Creating mandate {MandateCode} for institution {InstitutionId}", 
            request.MandateCode, institutionId);
        
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        var mandate = new SigningMandate
        {
            InstitutionId = institutionId,
            MandateCode = request.MandateCode,
            MandateName = request.MandateName,
            OperationType = request.OperationType,
            ThresholdType = request.ThresholdType,
            RequiredSignatures = request.RequiredSignatures,
            TotalSignatories = request.TotalSignatories,
            AmountThreshold = request.AmountThreshold,
            RequiredRoles = request.RequiredRoles,
            RequiresDualControl = request.RequiresDualControl,
            RequiresSegregationOfDuties = request.RequiresSegregationOfDuties,
            TimeoutMinutes = request.TimeoutMinutes,
            IsActive = true,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = request.CreatedBy
        };
        
        var createdMandate = await _identityRepository.AddMandateAsync(mandate);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.MANDATE_CREATED,
            ActorId = request.CreatedBy,
            ActorName = request.CreatedBy,
            Description = $"Mandate created: {mandate.MandateCode} ({mandate.ThresholdType})"
        });
        
        return createdMandate;
    }
    
    public async Task<SigningMandate> UpdateMandateAsync(Guid mandateId, UpdateMandateRequest request)
    {
        var mandate = await _identityRepository.GetMandateAsync(mandateId);
        if (mandate == null)
        {
            throw new InvalidOperationException($"Mandate {mandateId} not found");
        }
        
        if (request.MandateName != null) mandate.MandateName = request.MandateName;
        if (request.ThresholdType.HasValue) mandate.ThresholdType = request.ThresholdType.Value;
        if (request.RequiredSignatures.HasValue) mandate.RequiredSignatures = request.RequiredSignatures.Value;
        if (request.TotalSignatories.HasValue) mandate.TotalSignatories = request.TotalSignatories.Value;
        if (request.AmountThreshold.HasValue) mandate.AmountThreshold = request.AmountThreshold;
        if (request.RequiredRoles != null) mandate.RequiredRoles = request.RequiredRoles;
        if (request.RequiresDualControl.HasValue) mandate.RequiresDualControl = request.RequiresDualControl.Value;
        if (request.RequiresSegregationOfDuties.HasValue) mandate.RequiresSegregationOfDuties = request.RequiresSegregationOfDuties.Value;
        if (request.TimeoutMinutes.HasValue) mandate.TimeoutMinutes = request.TimeoutMinutes.Value;
        
        mandate.ModifiedAtUtc = DateTime.UtcNow;
        mandate.ModifiedBy = request.UpdatedBy;
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.MANDATE_UPDATED,
            ActorId = request.UpdatedBy,
            ActorName = request.UpdatedBy,
            Description = $"Mandate updated: {mandate.MandateCode}"
        });
        
        return mandate;
    }
    
    public async Task<List<SigningMandate>> GetMandatesAsync(Guid institutionId)
    {
        return await _identityRepository.GetMandatesForInstitutionAsync(institutionId);
    }
    
    public async Task<SigningMandate?> GetApplicableMandateAsync(string operationType, decimal? amount = null)
    {
        var institutions = await _identityRepository.GetActiveIdentitiesAsync();
        
        foreach (var institution in institutions)
        {
            var mandates = await _identityRepository.GetMandatesForInstitutionAsync(institution.Id);
            var applicableMandate = mandates
                .Where(m => m.IsActive && m.OperationType == operationType)
                .Where(m => !amount.HasValue || !m.AmountThreshold.HasValue || amount.Value >= m.AmountThreshold.Value)
                .OrderByDescending(m => m.AmountThreshold ?? 0)
                .FirstOrDefault();
            
            if (applicableMandate != null)
            {
                return applicableMandate;
            }
        }
        
        return null;
    }
    
    public async Task<SigningSession> InitiateSigningSessionAsync(Guid mandateId, Guid entryId, string initiatedBy)
    {
        _logger.LogInformation("Initiating signing session for mandate {MandateId}, entry {EntryId}", mandateId, entryId);
        
        var mandate = await _identityRepository.GetMandateAsync(mandateId);
        if (mandate == null)
        {
            throw new InvalidOperationException($"Mandate {mandateId} not found");
        }
        
        var session = new SigningSession
        {
            MandateId = mandateId,
            EntryId = entryId,
            SessionReference = $"SIGN-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}",
            Status = SigningSessionStatus.PENDING,
            RequiredSignatures = mandate.RequiredSignatures,
            CollectedSignatures = 0,
            InitiatedAtUtc = DateTime.UtcNow,
            InitiatedBy = initiatedBy,
            ExpiresAtUtc = DateTime.UtcNow.AddMinutes(mandate.TimeoutMinutes ?? 60)
        };
        
        var createdSession = await _identityRepository.CreateSigningSessionAsync(session);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = entryId,
            EventType = AuditEventType.SIGNING_SESSION_INITIATED,
            ActorId = initiatedBy,
            ActorName = initiatedBy,
            Description = $"Signing session initiated: {session.SessionReference}"
        });
        
        return createdSession;
    }
    
    public async Task<SigningSession?> GetSigningSessionAsync(Guid sessionId)
    {
        return await _identityRepository.GetSigningSessionAsync(sessionId);
    }
    
    public async Task<SignatureRecord> AddSignatureAsync(Guid sessionId, AddSignatureRequest request)
    {
        _logger.LogInformation("Adding signature to session {SessionId} from signatory {SignatoryId}", 
            sessionId, request.SignatoryId);
        
        var session = await _identityRepository.GetSigningSessionAsync(sessionId);
        if (session == null)
        {
            throw new InvalidOperationException($"Signing session {sessionId} not found");
        }
        
        if (session.Status != SigningSessionStatus.PENDING && session.Status != SigningSessionStatus.IN_PROGRESS)
        {
            throw new InvalidOperationException($"Signing session {sessionId} is not accepting signatures (Status: {session.Status})");
        }
        
        if (DateTime.UtcNow > session.ExpiresAtUtc)
        {
            session.Status = SigningSessionStatus.EXPIRED;
            await _identityRepository.UpdateSigningSessionAsync(session);
            throw new InvalidOperationException($"Signing session {sessionId} has expired");
        }
        
        var signatory = await _identityRepository.GetSignatoryAsync(request.SignatoryId);
        if (signatory == null)
        {
            throw new InvalidOperationException($"Signatory {request.SignatoryId} not found");
        }
        
        if (!signatory.IsActive || signatory.IsSuspended)
        {
            throw new InvalidOperationException($"Signatory {request.SignatoryId} is not active or is suspended");
        }
        
        if (session.Signatures.Any(s => s.SignatoryId == request.SignatoryId))
        {
            throw new InvalidOperationException($"Signatory {request.SignatoryId} has already signed this session");
        }
        
        var isValidSignature = await _signingService.VerifyAsync(session.SessionReference, request.LickSignature);
        
        var signatureRecord = new SignatureRecord
        {
            SessionId = sessionId,
            SignatoryId = request.SignatoryId,
            SignatoryUserId = signatory.UserId,
            SignatoryName = signatory.UserName,
            SignatoryRole = signatory.Role,
            SignedAtUtc = DateTime.UtcNow,
            LickSignature = request.LickSignature,
            SignatureHash = ComputeSignatureHash(request.LickSignature, DateTime.UtcNow),
            Comments = request.Comments,
            IpAddress = request.IpAddress,
            DeviceFingerprint = request.DeviceFingerprint,
            IsValid = isValidSignature
        };
        
        if (!isValidSignature)
        {
            signatureRecord.ValidationError = "LICK signature verification failed";
        }
        
        await _identityRepository.AddSignatureRecordAsync(signatureRecord);
        
        session.CollectedSignatures++;
        session.Status = SigningSessionStatus.IN_PROGRESS;
        session.Signatures.Add(signatureRecord);
        
        if (session.CollectedSignatures >= session.RequiredSignatures)
        {
            await CompleteSigningSessionAsync(sessionId);
        }
        else
        {
            await _identityRepository.UpdateSigningSessionAsync(session);
        }
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = session.EntryId,
            EventType = AuditEventType.SIGNATURE_ADDED,
            ActorId = signatory.UserId,
            ActorName = signatory.UserName,
            Description = $"Signature added to session {session.SessionReference} ({session.CollectedSignatures}/{session.RequiredSignatures})"
        });
        
        return signatureRecord;
    }
    
    public async Task<SigningSession> CompleteSigningSessionAsync(Guid sessionId)
    {
        var session = await _identityRepository.GetSigningSessionAsync(sessionId);
        if (session == null)
        {
            throw new InvalidOperationException($"Signing session {sessionId} not found");
        }
        
        if (session.CollectedSignatures < session.RequiredSignatures)
        {
            throw new InvalidOperationException($"Insufficient signatures: {session.CollectedSignatures}/{session.RequiredSignatures}");
        }
        
        session.Status = SigningSessionStatus.COMPLETED;
        session.CompletedAtUtc = DateTime.UtcNow;
        
        var updatedSession = await _identityRepository.UpdateSigningSessionAsync(session);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = session.EntryId,
            EventType = AuditEventType.SIGNING_SESSION_COMPLETED,
            ActorId = "SYSTEM",
            ActorName = "System",
            Description = $"Signing session completed: {session.SessionReference}"
        });
        
        _logger.LogInformation("Signing session {SessionReference} completed", session.SessionReference);
        
        return updatedSession;
    }
    
    public async Task<SigningSession> CancelSigningSessionAsync(Guid sessionId, string cancelledBy, string reason)
    {
        var session = await _identityRepository.GetSigningSessionAsync(sessionId);
        if (session == null)
        {
            throw new InvalidOperationException($"Signing session {sessionId} not found");
        }
        
        session.Status = SigningSessionStatus.CANCELLED;
        session.CompletedAtUtc = DateTime.UtcNow;
        
        var updatedSession = await _identityRepository.UpdateSigningSessionAsync(session);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = session.EntryId,
            EventType = AuditEventType.SIGNING_SESSION_CANCELLED,
            ActorId = cancelledBy,
            ActorName = cancelledBy,
            Description = $"Signing session cancelled: {session.SessionReference} - {reason}"
        });
        
        return updatedSession;
    }
    
    public async Task<DualControlValidationResult> ValidateDualControlAsync(Guid entryId, List<string> signatoryIds)
    {
        var result = new DualControlValidationResult
        {
            EntryId = entryId,
            IsValid = true
        };
        
        var signatories = new List<AuthorizedSignatory>();
        foreach (var signatoryId in signatoryIds)
        {
            if (Guid.TryParse(signatoryId, out var guid))
            {
                var signatory = await _identityRepository.GetSignatoryAsync(guid);
                if (signatory != null)
                {
                    signatories.Add(signatory);
                }
            }
        }
        
        result.CollectedSignatures = signatories.Count;
        
        if (signatories.Count < 2)
        {
            result.IsValid = false;
            result.Violations.Add("Dual control requires at least 2 signatories");
        }
        
        var uniqueUsers = signatories.Select(s => s.UserId).Distinct().Count();
        if (uniqueUsers < signatories.Count)
        {
            result.IsValid = false;
            result.Violations.Add("Same user cannot sign multiple times");
            result.SegregationOfDutiesMet = false;
        }
        else
        {
            result.SegregationOfDutiesMet = true;
        }
        
        var roles = signatories.Select(s => s.Role).Distinct().ToList();
        if (roles.Count < 2)
        {
            result.Violations.Add("Dual control should involve different roles for segregation of duties");
        }
        
        return result;
    }
    
    public async Task<RoleAssignment> AssignRoleAsync(Guid institutionId, AssignRoleRequest request)
    {
        _logger.LogInformation("Assigning role {Role} to user {UserId} in institution {InstitutionId}", 
            request.Role, request.UserId, institutionId);
        
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        if (institution == null)
        {
            throw new InvalidOperationException($"Institution {institutionId} not found");
        }
        
        var assignment = new RoleAssignment
        {
            InstitutionId = institutionId,
            UserId = request.UserId,
            UserName = request.UserName,
            Role = request.Role,
            Permissions = request.Permissions,
            IsActive = true,
            EffectiveFrom = request.EffectiveFrom,
            EffectiveTo = request.EffectiveTo,
            AssignedBy = request.AssignedBy,
            AssignedAtUtc = DateTime.UtcNow
        };
        
        institution.RoleAssignments.Add(assignment);
        await _identityRepository.UpdateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ROLE_ASSIGNED,
            ActorId = request.AssignedBy,
            ActorName = request.AssignedBy,
            Description = $"Role {request.Role} assigned to {request.UserName}"
        });
        
        return assignment;
    }
    
    public async Task<RoleAssignment> RevokeRoleAsync(Guid assignmentId, string revokedBy)
    {
        var institutions = await _identityRepository.GetActiveIdentitiesAsync();
        RoleAssignment? assignment = null;
        InstitutionalIdentity? institution = null;
        
        foreach (var inst in institutions)
        {
            assignment = inst.RoleAssignments.FirstOrDefault(r => r.Id == assignmentId);
            if (assignment != null)
            {
                institution = inst;
                break;
            }
        }
        
        if (assignment == null || institution == null)
        {
            throw new InvalidOperationException($"Role assignment {assignmentId} not found");
        }
        
        assignment.IsActive = false;
        assignment.RevokedBy = revokedBy;
        assignment.RevokedAtUtc = DateTime.UtcNow;
        
        await _identityRepository.UpdateIdentityAsync(institution);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ROLE_REVOKED,
            ActorId = revokedBy,
            ActorName = revokedBy,
            Description = $"Role {assignment.Role} revoked from {assignment.UserName}"
        });
        
        return assignment;
    }
    
    public async Task<List<RoleAssignment>> GetRoleAssignmentsAsync(Guid institutionId)
    {
        var institution = await _identityRepository.GetIdentityAsync(institutionId);
        return institution?.RoleAssignments ?? new List<RoleAssignment>();
    }
    
    public async Task<bool> HasPermissionAsync(string userId, string permission)
    {
        var institutions = await _identityRepository.GetActiveIdentitiesAsync();
        
        foreach (var institution in institutions)
        {
            var activeAssignments = institution.RoleAssignments
                .Where(r => r.UserId == userId && r.IsActive)
                .Where(r => r.EffectiveFrom <= DateTime.UtcNow)
                .Where(r => !r.EffectiveTo.HasValue || r.EffectiveTo.Value > DateTime.UtcNow);
            
            if (activeAssignments.Any(a => a.Permissions.Contains(permission) || a.Permissions.Contains("*")))
            {
                return true;
            }
        }
        
        return false;
    }
    
    private static string ComputeSignatureHash(string signature, DateTime timestamp)
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var data = $"{signature}|{timestamp:O}";
        var bytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
