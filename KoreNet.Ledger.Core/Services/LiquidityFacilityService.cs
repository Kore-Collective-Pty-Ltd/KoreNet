using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// Liquidity Facility service implementation for Infinity/Omega principals.
/// Manages balance-sheet principals, exposure limits, pricing, and ageing.
/// </summary>
public class LiquidityFacilityService : ILiquidityFacilityService
{
    private readonly ILogger<LiquidityFacilityService> _logger;
    private readonly ILiquidityFacilityRepository _facilityRepository;
    private readonly IAuditService _auditService;
    private readonly ISigningService _signingService;
    
    public LiquidityFacilityService(
        ILogger<LiquidityFacilityService> logger,
        ILiquidityFacilityRepository facilityRepository,
        IAuditService auditService,
        ISigningService signingService)
    {
        _logger = logger;
        _facilityRepository = facilityRepository;
        _auditService = auditService;
        _signingService = signingService;
    }
    
    public async Task<LiquidityFacility> CreateFacilityAsync(CreateFacilityRequest request)
    {
        _logger.LogInformation("Creating liquidity facility: {FacilityCode} ({FacilityType})", 
            request.FacilityCode, request.FacilityType);
        
        var facility = new LiquidityFacility
        {
            FacilityCode = request.FacilityCode,
            Name = request.Name,
            FacilityType = request.FacilityType,
            PrincipalInstitutionId = request.PrincipalInstitutionId.ToString(),
            PrincipalInstitutionName = request.PrincipalInstitutionName,
            Currency = request.Currency,
            TotalLimit = request.TotalLimit,
            UtilizedAmount = 0,
            SingleCounterpartyLimit = request.SingleCounterpartyLimit ?? request.TotalLimit * 0.25m,
            ConnectedCounterpartyLimit = request.ConnectedCounterpartyLimit ?? request.TotalLimit * 0.35m,
            DailyDrawdownLimit = request.DailyDrawdownLimit ?? request.TotalLimit * 0.10m,
            Pricing = request.Pricing ?? GetDefaultPricing(request.FacilityType),
            Ageing = request.Ageing ?? GetDefaultAgeing(request.FacilityType),
            IsActive = true,
            IsFrozen = false,
            EffectiveDate = request.EffectiveDate,
            ExpiryDate = request.ExpiryDate,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = request.CreatedBy
        };
        
        var createdFacility = await _facilityRepository.CreateFacilityAsync(facility);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.FACILITY_CREATED,
            ActorId = request.CreatedBy,
            ActorName = request.CreatedBy,
            Description = $"Liquidity facility created: {facility.FacilityCode}",
            NewValue = $"Type: {facility.FacilityType}, Limit: {facility.TotalLimit} {facility.Currency}"
        });
        
        _logger.LogInformation("Liquidity facility created: {FacilityId}", createdFacility.Id);
        
        return createdFacility;
    }
    
    public async Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId)
    {
        return await _facilityRepository.GetFacilityAsync(facilityId);
    }
    
    public async Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode)
    {
        return await _facilityRepository.GetFacilityByCodeAsync(facilityCode);
    }
    
    public async Task<List<LiquidityFacility>> GetActiveFacilitiesAsync()
    {
        return await _facilityRepository.GetActiveFacilitiesAsync();
    }
    
    public async Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type)
    {
        return await _facilityRepository.GetFacilitiesByTypeAsync(type);
    }
    
    public async Task<RecognizedLiquidityDeposit> RecognizeDepositAsync(Guid facilityId, RecognizeDepositRequest request)
    {
        _logger.LogInformation("Recognizing deposit for facility {FacilityId}: {Amount}", facilityId, request.Amount);
        
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        if (facility.IsFrozen)
        {
            throw new InvalidOperationException($"Facility {facilityId} is frozen: {facility.FreezeReason}");
        }
        
        var deposit = new RecognizedLiquidityDeposit
        {
            FacilityId = facilityId,
            DepositReference = GenerateDepositReference(),
            Amount = request.Amount,
            Currency = facility.Currency,
            SourceAccountId = request.SourceAccountId,
            SourceAccountName = request.SourceAccountName,
            ExternalReference = request.ExternalReference,
            ValueDate = request.ValueDate,
            MaturityDate = request.MaturityDate ?? DateTime.UtcNow.AddYears(1),
            RecognitionState = RecognitionState.FULL,
            RecognizedAtUtc = DateTime.UtcNow,
            RecognizedBy = request.RecognizedBy,
            IsActive = true
        };
        
        await _facilityRepository.AddDepositAsync(deposit);
        
        await _facilityRepository.UpdateFacilityAsync(facility);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.DEPOSIT_RECOGNIZED,
            ActorId = request.RecognizedBy,
            ActorName = request.RecognizedBy,
            Description = $"Deposit recognized: {deposit.DepositReference}",
            NewValue = $"Amount: {request.Amount} {facility.Currency}"
        });
        
        _logger.LogInformation("Deposit recognized: {DepositReference}", deposit.DepositReference);
        
        return deposit;
    }
    
    public async Task<FacilityDrawdown> DrawdownAsync(Guid facilityId, DrawdownRequest request)
    {
        _logger.LogInformation("Processing drawdown for facility {FacilityId}: {Amount}", facilityId, request.Amount);
        
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        if (facility.IsFrozen)
        {
            throw new InvalidOperationException($"Facility {facilityId} is frozen: {facility.FreezeReason}");
        }
        
        if (request.Amount > facility.AvailableAmount)
        {
            throw new InvalidOperationException($"Insufficient available amount. Requested: {request.Amount}, Available: {facility.AvailableAmount}");
        }
        
        var exposureValidation = await ValidateExposureAsync(facilityId, request.CounterpartyId, request.Amount);
        if (!exposureValidation.IsValid)
        {
            throw new InvalidOperationException($"Exposure validation failed: {string.Join(", ", exposureValidation.Violations)}");
        }
        
        var pricing = await CalculatePricingAsync(facilityId, request.Amount, request.TenorDays);
        
        var drawdown = new FacilityDrawdown
        {
            FacilityId = facilityId,
            DrawdownReference = GenerateDrawdownReference(),
            Amount = request.Amount,
            Currency = facility.Currency,
            CounterpartyId = request.CounterpartyId,
            CounterpartyName = request.CounterpartyName,
            Purpose = request.Purpose,
            DrawdownDate = DateTime.UtcNow,
            ExpectedRepaymentDate = request.ExpectedRepaymentDate ?? DateTime.UtcNow.AddDays(request.TenorDays),
            TenorDays = request.TenorDays,
            InterestRate = pricing.EffectiveRate,
            AccruedInterest = 0,
            RepaidAmount = 0,
            OutstandingAmount = request.Amount,
            Status = DrawdownStatus.ACTIVE,
            DrawnBy = request.DrawnBy
        };
        
        await _facilityRepository.AddDrawdownAsync(drawdown);
        
        facility.UtilizedAmount += request.Amount;
        await _facilityRepository.UpdateFacilityAsync(facility);
        
        await UpdateExposureAsync(facilityId, request.CounterpartyId, request.Amount);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.DRAWDOWN_EXECUTED,
            ActorId = request.DrawnBy,
            ActorName = request.DrawnBy,
            Description = $"Drawdown executed: {drawdown.DrawdownReference}",
            NewValue = $"Amount: {request.Amount} {facility.Currency}, Counterparty: {request.CounterpartyName}"
        });
        
        _logger.LogInformation("Drawdown executed: {DrawdownReference}", drawdown.DrawdownReference);
        
        return drawdown;
    }
    
    public async Task<FacilityDrawdown> RepayDrawdownAsync(Guid drawdownId, decimal amount, string repaidBy)
    {
        _logger.LogInformation("Processing repayment for drawdown {DrawdownId}: {Amount}", drawdownId, amount);
        
        var facilities = await _facilityRepository.GetActiveFacilitiesAsync();
        FacilityDrawdown? drawdown = null;
        LiquidityFacility? facility = null;
        
        foreach (var f in facilities)
        {
            drawdown = f.Drawdowns.FirstOrDefault(d => d.Id == drawdownId);
            if (drawdown != null)
            {
                facility = f;
                break;
            }
        }
        
        if (drawdown == null || facility == null)
        {
            throw new InvalidOperationException($"Drawdown {drawdownId} not found");
        }
        
        if (amount > drawdown.OutstandingAmount)
        {
            throw new InvalidOperationException($"Repayment amount exceeds outstanding. Repayment: {amount}, Outstanding: {drawdown.OutstandingAmount}");
        }
        
        drawdown.RepaidAmount += amount;
        drawdown.OutstandingAmount -= amount;
        drawdown.LastRepaymentDate = DateTime.UtcNow;
        
        if (drawdown.OutstandingAmount == 0)
        {
            drawdown.Status = DrawdownStatus.REPAID;
            drawdown.ActualRepaymentDate = DateTime.UtcNow;
        }
        
        facility.UtilizedAmount -= amount;
        await _facilityRepository.UpdateFacilityAsync(facility);
        
        await UpdateExposureAsync(facility.Id, drawdown.CounterpartyId, -amount);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.REPAYMENT_RECEIVED,
            ActorId = repaidBy,
            ActorName = repaidBy,
            Description = $"Repayment received: {drawdown.DrawdownReference}",
            NewValue = $"Amount: {amount} {facility.Currency}, Outstanding: {drawdown.OutstandingAmount}"
        });
        
        _logger.LogInformation("Repayment processed for drawdown {DrawdownReference}", drawdown.DrawdownReference);
        
        return drawdown;
    }
    
    public async Task<LiquidityFacility> FreezeFacilityAsync(Guid facilityId, string frozenBy, string reason)
    {
        _logger.LogWarning("Freezing facility {FacilityId}: {Reason}", facilityId, reason);
        
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        facility.IsFrozen = true;
        facility.FreezeReason = reason;
        facility.ModifiedAtUtc = DateTime.UtcNow;
        facility.ModifiedBy = frozenBy;
        
        var updatedFacility = await _facilityRepository.UpdateFacilityAsync(facility);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.FACILITY_FROZEN,
            ActorId = frozenBy,
            ActorName = frozenBy,
            Description = $"Facility frozen: {facility.FacilityCode} - {reason}"
        });
        
        return updatedFacility;
    }
    
    public async Task<LiquidityFacility> UnfreezeFacilityAsync(Guid facilityId, string unfrozenBy)
    {
        _logger.LogInformation("Unfreezing facility {FacilityId}", facilityId);
        
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        facility.IsFrozen = false;
        facility.FreezeReason = null;
        facility.ModifiedAtUtc = DateTime.UtcNow;
        facility.ModifiedBy = unfrozenBy;
        
        var updatedFacility = await _facilityRepository.UpdateFacilityAsync(facility);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.FACILITY_UNFROZEN,
            ActorId = unfrozenBy,
            ActorName = unfrozenBy,
            Description = $"Facility unfrozen: {facility.FacilityCode}"
        });
        
        return updatedFacility;
    }
    
    public async Task<FacilityUtilizationReport> GetUtilizationReportAsync(Guid facilityId)
    {
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        var exposures = await _facilityRepository.GetExposuresAsync(facilityId);
        
        return new FacilityUtilizationReport
        {
            FacilityId = facilityId,
            FacilityCode = facility.FacilityCode,
            TotalLimit = facility.TotalLimit,
            UtilizedAmount = facility.UtilizedAmount,
            AvailableAmount = facility.AvailableAmount,
            UtilizationPercentage = facility.UtilizationPercentage,
            ActiveDrawdowns = facility.Drawdowns.Count(d => d.Status == DrawdownStatus.ACTIVE),
            ActiveDeposits = facility.Deposits.Count(d => d.IsActive),
            TotalDeposits = facility.Deposits.Where(d => d.IsActive).Sum(d => d.Amount),
            TotalDrawdowns = facility.Drawdowns.Sum(d => d.Amount),
            TotalRepayments = facility.Drawdowns.Sum(d => d.RepaidAmount),
            NetPosition = facility.AvailableAmount - facility.UtilizedAmount,
            ExposureByCounterparty = exposures.ToDictionary(e => e.CounterpartyId, e => e.CurrentExposure)
        };
    }
    
    public async Task<List<AgeingBucketReport>> GetAgeingReportAsync(Guid facilityId)
    {
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        var buckets = facility.Ageing?.Buckets ?? GetDefaultAgeing(facility.FacilityType).Buckets;
        var activeDrawdowns = facility.Drawdowns.Where(d => d.Status == DrawdownStatus.ACTIVE).ToList();
        var totalOutstanding = activeDrawdowns.Sum(d => d.OutstandingAmount);
        
        var report = new List<AgeingBucketReport>();
        
        foreach (var bucket in buckets)
        {
            var drawdownsInBucket = activeDrawdowns.Where(d =>
            {
                var daysOutstanding = (DateTime.UtcNow - d.DrawdownDate).Days;
                return daysOutstanding >= bucket.FromDays && daysOutstanding < bucket.ToDays;
            }).ToList();
            
            var bucketAmount = drawdownsInBucket.Sum(d => d.OutstandingAmount);
            
            report.Add(new AgeingBucketReport
            {
                BucketName = bucket.BucketName,
                FromDays = bucket.FromDays,
                ToDays = bucket.ToDays,
                Amount = bucketAmount,
                Count = drawdownsInBucket.Count,
                Percentage = totalOutstanding > 0 ? bucketAmount / totalOutstanding * 100 : 0,
                IsOverdue = bucket.FromDays > (facility.Ageing?.MaxTenorDays ?? 365)
            });
        }
        
        return report;
    }
    
    public async Task<ExposureValidationResult> ValidateExposureAsync(Guid facilityId, string counterpartyId, decimal amount)
    {
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        var currentExposure = await _facilityRepository.GetTotalExposureForCounterpartyAsync(counterpartyId);
        var proposedExposure = currentExposure + amount;
        
        var result = new ExposureValidationResult
        {
            FacilityId = facilityId,
            CounterpartyId = counterpartyId,
            RequestedAmount = amount,
            CurrentExposure = currentExposure,
            ProposedExposure = proposedExposure,
            SingleCounterpartyLimit = facility.SingleCounterpartyLimit,
            AvailableHeadroom = facility.SingleCounterpartyLimit - currentExposure,
            IsValid = true
        };
        
        if (proposedExposure > facility.SingleCounterpartyLimit)
        {
            result.IsValid = false;
            result.Violations.Add($"Single counterparty limit exceeded. Limit: {facility.SingleCounterpartyLimit}, Proposed: {proposedExposure}");
        }
        
        if (amount > facility.DailyDrawdownLimit)
        {
            result.IsValid = false;
            result.Violations.Add($"Daily drawdown limit exceeded. Limit: {facility.DailyDrawdownLimit}, Requested: {amount}");
        }
        
        if (amount > facility.AvailableAmount)
        {
            result.IsValid = false;
            result.Violations.Add($"Insufficient available amount. Available: {facility.AvailableAmount}, Requested: {amount}");
        }
        
        if (proposedExposure > facility.SingleCounterpartyLimit * 0.80m)
        {
            result.Warnings.Add($"Approaching single counterparty limit (80%+)");
        }
        
        return result;
    }
    
    public async Task UpdateExposureAsync(Guid facilityId, string counterpartyId, decimal exposureChange)
    {
        var exposures = await _facilityRepository.GetExposuresAsync(facilityId);
        var exposure = exposures.FirstOrDefault(e => e.CounterpartyId == counterpartyId);
        
        if (exposure == null)
        {
            var facility = await _facilityRepository.GetFacilityAsync(facilityId);
            exposure = new CounterpartyExposure
            {
                FacilityId = facilityId,
                CounterpartyId = counterpartyId,
                CounterpartyName = counterpartyId,
                Currency = facility?.Currency ?? "USD",
                CurrentExposure = 0,
                ExposureLimit = facility?.SingleCounterpartyLimit ?? 0
            };
        }
        
        exposure.CurrentExposure += exposureChange;
        exposure.UtilizationPercentage = exposure.ExposureLimit > 0 
            ? exposure.CurrentExposure / exposure.ExposureLimit * 100 
            : 0;
        exposure.LastUpdatedUtc = DateTime.UtcNow;
        
        await _facilityRepository.UpdateExposureAsync(exposure);
    }
    
    public async Task<decimal> CalculateInterestAsync(Guid facilityId, DateTime fromDate, DateTime toDate)
    {
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        var activeDrawdowns = facility.Drawdowns.Where(d => d.Status == DrawdownStatus.ACTIVE).ToList();
        decimal totalInterest = 0;
        
        foreach (var drawdown in activeDrawdowns)
        {
            var days = (toDate - fromDate).Days;
            var dayCountFactor = GetDayCountFactor(facility.Pricing?.DayCountConvention ?? "ACT/360", days);
            var interest = drawdown.OutstandingAmount * drawdown.InterestRate * dayCountFactor;
            totalInterest += interest;
        }
        
        return totalInterest;
    }
    
    public async Task<FacilityPricingResult> CalculatePricingAsync(Guid facilityId, decimal amount, int tenorDays)
    {
        var facility = await _facilityRepository.GetFacilityAsync(facilityId);
        if (facility == null)
        {
            throw new InvalidOperationException($"Facility {facilityId} not found");
        }
        
        var pricing = facility.Pricing ?? GetDefaultPricing(facility.FacilityType);
        var effectiveRate = pricing.BaseRateValue + (pricing.SpreadBps / 10000m);
        var dayCountFactor = GetDayCountFactor(pricing.DayCountConvention, tenorDays);
        var interestAmount = amount * effectiveRate * dayCountFactor;
        var commitmentFee = amount * (pricing.CommitmentFeeBps / 10000m) * dayCountFactor;
        var utilizationFee = amount * (pricing.UtilizationFeeBps / 10000m) * dayCountFactor;
        
        return new FacilityPricingResult
        {
            FacilityId = facilityId,
            Amount = amount,
            TenorDays = tenorDays,
            BaseRate = pricing.BaseRateValue,
            SpreadBps = pricing.SpreadBps,
            EffectiveRate = effectiveRate,
            InterestAmount = interestAmount,
            CommitmentFee = commitmentFee,
            UtilizationFee = utilizationFee,
            TotalCost = interestAmount + commitmentFee + utilizationFee,
            DayCountConvention = pricing.DayCountConvention
        };
    }
    
    private static FacilityPricing GetDefaultPricing(LiquidityFacilityType facilityType)
    {
        return facilityType switch
        {
            LiquidityFacilityType.INFINITY => new FacilityPricing
            {
                BaseRate = "SOFR",
                BaseRateValue = 0.0525m,
                SpreadBps = 150,
                CommitmentFeeBps = 25,
                UtilizationFeeBps = 10,
                DayCountConvention = "ACT/360",
                InterestFrequency = "MONTHLY"
            },
            LiquidityFacilityType.OMEGA => new FacilityPricing
            {
                BaseRate = "SOFR",
                BaseRateValue = 0.0550m,
                SpreadBps = 175,
                CommitmentFeeBps = 30,
                UtilizationFeeBps = 15,
                DayCountConvention = "ACT/360",
                InterestFrequency = "MONTHLY"
            },
            LiquidityFacilityType.INTRADAY => new FacilityPricing
            {
                BaseRate = "SOFR",
                BaseRateValue = 0.0500m,
                SpreadBps = 100,
                CommitmentFeeBps = 0,
                UtilizationFeeBps = 5,
                DayCountConvention = "ACT/360",
                InterestFrequency = "DAILY"
            },
            LiquidityFacilityType.OVERNIGHT => new FacilityPricing
            {
                BaseRate = "SOFR",
                BaseRateValue = 0.0510m,
                SpreadBps = 125,
                CommitmentFeeBps = 10,
                UtilizationFeeBps = 8,
                DayCountConvention = "ACT/360",
                InterestFrequency = "DAILY"
            },
            _ => new FacilityPricing
            {
                BaseRate = "SOFR",
                BaseRateValue = 0.0500m,
                SpreadBps = 150,
                CommitmentFeeBps = 25,
                UtilizationFeeBps = 10,
                DayCountConvention = "ACT/360",
                InterestFrequency = "MONTHLY"
            }
        };
    }
    
    private static FacilityAgeing GetDefaultAgeing(LiquidityFacilityType facilityType)
    {
        var maxTenor = facilityType switch
        {
            LiquidityFacilityType.INTRADAY => 1,
            LiquidityFacilityType.OVERNIGHT => 1,
            LiquidityFacilityType.INFINITY => 365,
            LiquidityFacilityType.OMEGA => 180,
            _ => 90
        };
        
        return new FacilityAgeing
        {
            MaxTenorDays = maxTenor,
            GracePeriodDays = 3,
            OverduePenaltyBps = 200,
            Buckets = new List<AgeingBucket>
            {
                new() { BucketName = "Current", FromDays = 0, ToDays = 30 },
                new() { BucketName = "30-60 Days", FromDays = 30, ToDays = 60 },
                new() { BucketName = "60-90 Days", FromDays = 60, ToDays = 90 },
                new() { BucketName = "90-180 Days", FromDays = 90, ToDays = 180 },
                new() { BucketName = "180+ Days", FromDays = 180, ToDays = int.MaxValue }
            }
        };
    }
    
    private static decimal GetDayCountFactor(string convention, int days)
    {
        return convention switch
        {
            "ACT/360" => days / 360m,
            "ACT/365" => days / 365m,
            "30/360" => days / 360m,
            _ => days / 360m
        };
    }
    
    private static string GenerateDepositReference()
    {
        return $"DEP-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}";
    }
    
    private static string GenerateDrawdownReference()
    {
        return $"DRW-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}";
    }
}
