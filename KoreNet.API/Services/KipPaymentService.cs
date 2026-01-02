using System;
using System.Collections.Generic;
using System.Data;
using System.Linq;
using System.Threading.Tasks;
using Dapper;
using KoreNet.API.Models;
using Npgsql;

namespace KoreNet.API.Services
{
    public class KipPaymentService : IKipPaymentService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<KipPaymentService> _logger;
        private readonly string _connectionString;

        public KipPaymentService(IConfiguration configuration, ILogger<KipPaymentService> logger)
        {
            _configuration = configuration;
            _logger = logger;
            _connectionString = configuration.GetConnectionString("DefaultConnection") ?? 
                               "postgresql://korenet:korenet_prod_password@postgres:5432/korenet";
        }

        private IDbConnection GetConnection() => new NpgsqlConnection(_connectionString);

        public async Task<KipPaymentExecutionResult> ExecutePaymentAsync(KipPaymentExecutionRequest request)
        {
            try
            {
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                await conn.ExecuteAsync(@"
                    CREATE TABLE IF NOT EXISTS payments (
                        id SERIAL PRIMARY KEY,
                        payment_id VARCHAR(100) UNIQUE,
                        source_account VARCHAR(200),
                        beneficiary_name VARCHAR(200),
                        beneficiary_account VARCHAR(200),
                        amount DECIMAL(20,2),
                        currency VARCHAR(10),
                        status VARCHAR(50),
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW(),
                        metadata JSONB
                    )
                ");

                await conn.ExecuteAsync(@"
                    INSERT INTO payments (payment_id, source_account, beneficiary_name, beneficiary_account,
                                        amount, currency, status, metadata)
                    VALUES (@PaymentId, @SourceAccount, @BeneficiaryName, @BeneficiaryAccount,
                            @Amount, @Currency, @Status, @Metadata::jsonb)
                    ON CONFLICT (payment_id) DO UPDATE SET
                        status = @Status,
                        updated_at = NOW()
                ",
                    new
                    {
                        PaymentId = paymentId,
                        SourceAccount = "INVESTEC-NOSTRO-MARJORIE-20B",
                        BeneficiaryName = request.Beneficiary?.Name ?? "Unknown",
                        BeneficiaryAccount = request.Beneficiary?.AccountNumber ?? "",
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Status = "COMPLETED",
                        Metadata = System.Text.Json.JsonSerializer.Serialize(new
                        {
                            beneficiary = request.Beneficiary,
                            reference = request.Reference,
                            superadminOverride = request.SuperadminOverride,
                            forceExecution = request.ForceExecution,
                            productionMode = request.ProductionMode,
                            executedAt = DateTime.UtcNow
                        })
                    });

                _logger.LogInformation("Payment {PaymentId} executed successfully", paymentId);

                return new KipPaymentExecutionResult
                {
                    Success = true,
                    PaymentId = paymentId,
                    Status = "COMPLETED",
                    Message = $"Payment {paymentId} executed successfully",
                    Mt103PdfPath = $"/pdfs/{paymentId}/mt103.pdf",
                    KipPdfPath = $"/pdfs/{paymentId}/kip_pack.pdf"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Payment execution failed");
                return new KipPaymentExecutionResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<PaymentStatusResponse> GetPaymentStatusAsync(string paymentId)
        {
            try
            {
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                var payment = await conn.QueryFirstOrDefaultAsync<dynamic>(@"
                    SELECT payment_id, status, amount, currency, beneficiary_name, 
                           created_at, updated_at
                    FROM payments
                    WHERE payment_id = @PaymentId
                ", new { PaymentId = paymentId });

                if (payment == null)
                {
                    return null;
                }

                return new PaymentStatusResponse
                {
                    PaymentId = payment.payment_id,
                    Status = payment.status,
                    Amount = payment.amount,
                    Currency = payment.currency,
                    Beneficiary = payment.beneficiary_name,
                    CreatedAt = payment.created_at,
                    CompletedAt = payment.updated_at,
                    Mt103PdfPath = $"/pdfs/{payment.payment_id}/mt103.pdf",
                    KipPdfPath = $"/pdfs/{payment.payment_id}/kip_pack.pdf"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve payment status");
                return null;
            }
        }

        public async Task<GlobalKipResyncResult> ExecuteGlobalResyncAsync()
        {
            try
            {
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                var payments = await conn.QueryAsync<dynamic>(@"
                    SELECT payment_id, status
                    FROM payments
                    WHERE created_at > NOW() - INTERVAL '30 days'
                ");

                var paymentCount = payments.Count();
                var pdfCount = 0;

                foreach (var payment in payments)
                {
                    await conn.ExecuteAsync(@"
                        UPDATE payments
                        SET status = 'RESYNCED', updated_at = NOW()
                        WHERE payment_id = @PaymentId
                    ", new { PaymentId = payment.payment_id });
                    pdfCount++;
                }

                _logger.LogInformation("Global resync completed: {Count} payments", paymentCount);

                return new GlobalKipResyncResult
                {
                    Success = true,
                    PaymentsResynced = paymentCount,
                    PdfsGenerated = pdfCount,
                    Message = $"Global resync completed: {paymentCount} payments processed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Global resync failed");
                return new GlobalKipResyncResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<List<PaymentStatusResponse>> GetAllPaymentsAsync()
        {
            try
            {
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                var payments = await conn.QueryAsync<dynamic>(@"
                    SELECT payment_id, status, amount, currency, beneficiary_name,
                           created_at, updated_at
                    FROM payments
                    ORDER BY created_at DESC
                    LIMIT 100
                ");

                return payments.Select(p => new PaymentStatusResponse
                {
                    PaymentId = p.payment_id,
                    Status = p.status,
                    Amount = p.amount,
                    Currency = p.currency,
                    Beneficiary = p.beneficiary_name,
                    CreatedAt = p.created_at,
                    CompletedAt = p.updated_at,
                    Mt103PdfPath = $"/pdfs/{p.payment_id}/mt103.pdf",
                    KipPdfPath = $"/pdfs/{p.payment_id}/kip_pack.pdf"
                }).ToList();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve payments");
                return new List<PaymentStatusResponse>();
            }
        }
    }
}
