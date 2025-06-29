using System;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace Stablecoin.Module.Services
{
    public class StablecoinService
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public StablecoinService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<double> CalculateTransitionAlphaAsync(double timeInDays)
        {
            var alpha = 0.5 * (1 - Math.Exp(-timeInDays / 180));
            
            await _auditTrail.LogAsync("TransitionAlphaCalculated", new 
            { 
                timeInDays,
                alpha,
                timestamp = DateTime.UtcNow
            });

            return alpha;
        }

        public async Task<double> CalculateTargetPriceAsync(double eurPrice, double meBasketPrice, double meBasketInitial, double alpha)
        {
            var targetPrice = (1 - alpha) * eurPrice + alpha * (meBasketPrice / meBasketInitial);
            
            await _auditTrail.LogAsync("TargetPriceCalculated", new 
            { 
                eurPrice,
                meBasketPrice,
                meBasketInitial,
                alpha,
                targetPrice,
                timestamp = DateTime.UtcNow
            });

            return targetPrice;
        }

        public async Task<double> CalculateSupplyFeedbackAsync(double k, double targetPrice, double marketPrice, double currentSupply)
        {
            var supplyChange = k * (targetPrice - marketPrice) * currentSupply;
            
            await _auditTrail.LogAsync("SupplyFeedbackCalculated", new 
            { 
                k,
                targetPrice,
                marketPrice,
                currentSupply,
                supplyChange,
                timestamp = DateTime.UtcNow
            });

            return supplyChange;
        }

        public async Task<bool> ValidateCollateralizationAsync(double cEur, double cMe, double gamma, double supply)
        {
            var totalReserve = cEur + cMe;
            var requiredReserve = gamma * supply;
            var isValid = totalReserve >= requiredReserve;
            
            await _auditTrail.LogComplianceEventAsync("CollateralizationValidation", new 
            { 
                cEur,
                cMe,
                totalReserve,
                gamma,
                supply,
                requiredReserve,
                isValid,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }
    }
}
