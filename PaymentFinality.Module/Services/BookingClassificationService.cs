using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Models;
using System.Security.Cryptography;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Booking Classification Engine Implementation.
    /// 
    /// Every payment must be classified into:
    /// - Customer deposit → Retail GL
    /// - Escrow → Trust GL
    /// - Treasury investment → Treasury GL
    /// - Intercompany → House GL
    /// - Unknown → Suspense (hard alert)
    /// 
    /// Wrong classification must:
    /// - Block finality
    /// - Trigger human review
    /// - Be permanently logged
    /// </summary>
    public class BookingClassificationService : IBookingClassificationService
    {
        private readonly PaymentFinalityDbContext _dbContext;
        private readonly ILogger<BookingClassificationService> _logger;

        // GL Account mappings per booking class
        private static readonly Dictionary<string, string> GLAccountMappings = new()
        {
            { BookingClassification.CUSTOMER_DEPOSIT, "GL-RETAIL-1000" },
            { BookingClassification.ESCROW, "GL-TRUST-2000" },
            { BookingClassification.TREASURY_INVESTMENT, "GL-TREASURY-3000" },
            { BookingClassification.INTERCOMPANY, "GL-HOUSE-4000" },
            { BookingClassification.UNKNOWN, "GL-SUSPENSE-9999" }
        };

        // Asset classification mappings
        private static readonly Dictionary<string, string> AssetClassificationMappings = new()
        {
            { BookingClassification.CUSTOMER_DEPOSIT, AssetClassifications.DEPOSIT },
            { BookingClassification.ESCROW, AssetClassifications.ESCROW },
            { BookingClassification.TREASURY_INVESTMENT, AssetClassifications.INVESTMENT },
            { BookingClassification.INTERCOMPANY, AssetClassifications.INTERCOMPANY },
            { BookingClassification.UNKNOWN, AssetClassifications.DEPOSIT }
        };

        // Legal ownership class mappings
        private static readonly Dictionary<string, string> LegalOwnershipMappings = new()
        {
            { BookingClassification.CUSTOMER_DEPOSIT, LegalOwnershipClasses.CUSTOMER },
            { BookingClassification.ESCROW, LegalOwnershipClasses.TRUST },
            { BookingClassification.TREASURY_INVESTMENT, LegalOwnershipClasses.CORPORATE },
            { BookingClassification.INTERCOMPANY, LegalOwnershipClasses.CORPORATE },
            { BookingClassification.UNKNOWN, LegalOwnershipClasses.PENDING }
        };

        public BookingClassificationService(
            PaymentFinalityDbContext dbContext,
            ILogger<BookingClassificationService> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        public async Task<BookingClassificationResult> ClassifyPaymentAsync(ClassifyPaymentRequest request, CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Classifying payment {KoreId}", request.KoreId);

            var result = new BookingClassificationResult
            {
                Success = true,
                Confidence = 0.0
            };

            // Classification rules based on payment characteristics
            var bookingClass = DetermineBookingClass(request, out var confidence, out var warnings);

            result.BookingClass = bookingClass;
            result.TargetGLAccount = GetTargetGLAccount(bookingClass);
            result.AssetClassification = AssetClassificationMappings.GetValueOrDefault(bookingClass, AssetClassifications.DEPOSIT);
            result.LegalOwnershipClass = LegalOwnershipMappings.GetValueOrDefault(bookingClass, LegalOwnershipClasses.PENDING);
            result.Confidence = confidence;
            result.Warnings = warnings;

            // UNKNOWN classification requires human review - NO SILENT SUSPENSE
            if (bookingClass == BookingClassification.UNKNOWN)
            {
                result.RequiresHumanReview = true;
                result.ReviewReason = "Payment could not be automatically classified. Manual review required.";
                _logger.LogWarning("Payment {KoreId} classified as UNKNOWN - requires human review", request.KoreId);
            }

            // Low confidence also requires human review
            if (confidence < 0.8 && bookingClass != BookingClassification.UNKNOWN)
            {
                result.RequiresHumanReview = true;
                result.ReviewReason = $"Classification confidence ({confidence:P0}) below threshold. Manual verification recommended.";
                _logger.LogWarning("Payment {KoreId} has low classification confidence ({Confidence:P0})", request.KoreId, confidence);
            }

            // Log classification for audit
            await LogClassificationAsync(request.KoreId, result, cancellationToken);

            return result;
        }

        public string GetTargetGLAccount(string bookingClass)
        {
            return GLAccountMappings.GetValueOrDefault(bookingClass, GLAccountMappings[BookingClassification.UNKNOWN]);
        }

        public async Task<BookingValidationResult> ValidateClassificationAsync(string koreId, string bookingClass, CancellationToken cancellationToken = default)
        {
            var errors = new List<string>();
            var warnings = new List<string>();

            // Validate booking class is known
            if (!BookingClassification.IsValidClass(bookingClass))
            {
                errors.Add($"Invalid booking class: {bookingClass}");
            }

            // UNKNOWN classification blocks finality
            if (bookingClass == BookingClassification.UNKNOWN)
            {
                errors.Add("UNKNOWN booking class blocks finality. Human review required.");
            }

            // Validate GL account exists
            var glAccount = GetTargetGLAccount(bookingClass);
            if (string.IsNullOrEmpty(glAccount))
            {
                errors.Add($"No GL account mapping for booking class: {bookingClass}");
            }

            // Check for existing booking instruction
            var existingInstruction = await _dbContext.BookingInstructions
                .AsNoTracking()
                .FirstOrDefaultAsync(b => b.KoreId == koreId && b.Status != BookingInstructionStatus.REJECTED, cancellationToken);

            if (existingInstruction != null && existingInstruction.BookingClass != bookingClass)
            {
                warnings.Add($"Existing booking instruction has different class: {existingInstruction.BookingClass}");
            }

            return new BookingValidationResult
            {
                IsValid = !errors.Any(),
                Errors = errors,
                Warnings = warnings,
                ValidatedAt = DateTime.UtcNow
            };
        }

        public async Task<BookingInstructionEntity> FlagForHumanReviewAsync(string koreId, string reason, CancellationToken cancellationToken = default)
        {
            var payment = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var now = DateTime.UtcNow;

            // Create or update booking instruction with human review flag
            var instruction = await _dbContext.BookingInstructions
                .FirstOrDefaultAsync(b => b.PaymentFinalityId == payment.Id, cancellationToken);

            if (instruction == null)
            {
                instruction = new BookingInstructionEntity
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    PaymentFinalityId = payment.Id,
                    KoreId = koreId,
                    CorrelationId = payment.CorrelationId,
                    BookingClass = BookingClassification.UNKNOWN,
                    PostingGLAccount = GetTargetGLAccount(BookingClassification.UNKNOWN),
                    SubledgerTarget = "SUSPENSE",
                    AssetClassification = AssetClassifications.DEPOSIT,
                    LegalOwnershipClass = LegalOwnershipClasses.PENDING,
                    ComplianceState = ComplianceStates.PENDING,
                    Amount = payment.Amount,
                    Currency = payment.Currency,
                    ValueDate = payment.ValueDate,
                    Status = BookingInstructionStatus.PENDING,
                    RequiresHumanReview = true,
                    HumanReviewReason = reason,
                    CreatedAt = now,
                    CreatedBy = "BOOKING_CLASSIFICATION_ENGINE"
                };
                _dbContext.BookingInstructions.Add(instruction);
            }
            else
            {
                instruction.RequiresHumanReview = true;
                instruction.HumanReviewReason = reason;
                instruction.UpdatedAt = now;
                instruction.UpdatedBy = "BOOKING_CLASSIFICATION_ENGINE";
            }

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogWarning("Payment {KoreId} flagged for human review: {Reason}", koreId, reason);

            return instruction;
        }

        private string DetermineBookingClass(ClassifyPaymentRequest request, out double confidence, out List<string> warnings)
        {
            warnings = new List<string>();
            var scores = new Dictionary<string, double>
            {
                { BookingClassification.CUSTOMER_DEPOSIT, 0 },
                { BookingClassification.ESCROW, 0 },
                { BookingClassification.TREASURY_INVESTMENT, 0 },
                { BookingClassification.INTERCOMPANY, 0 }
            };

            // Rule 1: Check payment purpose
            if (!string.IsNullOrEmpty(request.PaymentPurpose))
            {
                var purpose = request.PaymentPurpose.ToUpperInvariant();

                if (purpose.Contains("ESCROW") || purpose.Contains("TRUST") || purpose.Contains("HOLDBACK"))
                {
                    scores[BookingClassification.ESCROW] += 0.4;
                }
                else if (purpose.Contains("INVESTMENT") || purpose.Contains("TREASURY") || purpose.Contains("BOND"))
                {
                    scores[BookingClassification.TREASURY_INVESTMENT] += 0.4;
                }
                else if (purpose.Contains("INTERCOMPANY") || purpose.Contains("INTERNAL") || purpose.Contains("HOUSE"))
                {
                    scores[BookingClassification.INTERCOMPANY] += 0.4;
                }
                else if (purpose.Contains("DEPOSIT") || purpose.Contains("CREDIT") || purpose.Contains("PAYMENT"))
                {
                    scores[BookingClassification.CUSTOMER_DEPOSIT] += 0.3;
                }
            }

            // Rule 2: Check sender/receiver institutions
            if (!string.IsNullOrEmpty(request.SenderInstitution) && !string.IsNullOrEmpty(request.ReceiverInstitution))
            {
                var sender = request.SenderInstitution.ToUpperInvariant();
                var receiver = request.ReceiverInstitution.ToUpperInvariant();

                // Same institution = likely intercompany
                if (sender == receiver || sender.Contains("KORE") && receiver.Contains("KORE"))
                {
                    scores[BookingClassification.INTERCOMPANY] += 0.3;
                }

                // Trust company = likely escrow
                if (sender.Contains("TRUST") || receiver.Contains("TRUST"))
                {
                    scores[BookingClassification.ESCROW] += 0.2;
                }
            }

            // Rule 3: Check amount thresholds
            if (request.Amount >= 10_000_000) // 10M+
            {
                scores[BookingClassification.TREASURY_INVESTMENT] += 0.2;
                warnings.Add("High-value payment may require additional review");
            }
            else if (request.Amount >= 1_000_000) // 1M+
            {
                scores[BookingClassification.TREASURY_INVESTMENT] += 0.1;
            }
            else
            {
                scores[BookingClassification.CUSTOMER_DEPOSIT] += 0.2;
            }

            // Rule 4: Check beneficiary patterns
            if (!string.IsNullOrEmpty(request.BeneficiaryName))
            {
                var beneficiary = request.BeneficiaryName.ToUpperInvariant();

                if (beneficiary.Contains("ESCROW") || beneficiary.Contains("TRUST"))
                {
                    scores[BookingClassification.ESCROW] += 0.3;
                }
                else if (beneficiary.Contains("TREASURY") || beneficiary.Contains("INVESTMENT"))
                {
                    scores[BookingClassification.TREASURY_INVESTMENT] += 0.3;
                }
                else if (beneficiary.Contains("KORE") || beneficiary.Contains("INTERNAL"))
                {
                    scores[BookingClassification.INTERCOMPANY] += 0.2;
                }
            }

            // Rule 5: Check remittance info
            if (!string.IsNullOrEmpty(request.RemittanceInfo))
            {
                var remittance = request.RemittanceInfo.ToUpperInvariant();

                if (remittance.Contains("ESCROW") || remittance.Contains("TRUST"))
                {
                    scores[BookingClassification.ESCROW] += 0.2;
                }
                else if (remittance.Contains("INVESTMENT") || remittance.Contains("BOND"))
                {
                    scores[BookingClassification.TREASURY_INVESTMENT] += 0.2;
                }
            }

            // Find highest scoring class
            var maxScore = scores.Max(s => s.Value);
            var topClass = scores.FirstOrDefault(s => s.Value == maxScore).Key;

            // If no clear classification or very low score, mark as UNKNOWN
            if (maxScore < 0.3)
            {
                confidence = maxScore;
                warnings.Add("Insufficient classification signals - defaulting to UNKNOWN");
                return BookingClassification.UNKNOWN;
            }

            // Check for ambiguous classification (multiple high scores)
            var highScores = scores.Where(s => s.Value >= maxScore - 0.1).ToList();
            if (highScores.Count > 1)
            {
                warnings.Add($"Ambiguous classification between: {string.Join(", ", highScores.Select(s => s.Key))}");
                confidence = maxScore * 0.8; // Reduce confidence for ambiguous cases
            }
            else
            {
                confidence = Math.Min(maxScore + 0.3, 1.0); // Boost confidence for clear cases
            }

            return topClass ?? BookingClassification.UNKNOWN;
        }

        private async Task LogClassificationAsync(string koreId, BookingClassificationResult result, CancellationToken cancellationToken)
        {
            // Log to audit trail (in production, this would go to an audit service)
            _logger.LogInformation(
                "Classification audit: KoreId={KoreId}, Class={Class}, GL={GL}, Confidence={Confidence:P0}, RequiresReview={RequiresReview}",
                koreId,
                result.BookingClass,
                result.TargetGLAccount,
                result.Confidence,
                result.RequiresHumanReview);

            await Task.CompletedTask; // Production: async operation completed
        }
    }
}
