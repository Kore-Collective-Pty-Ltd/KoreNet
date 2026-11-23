using Grpc.Core;
using UMA.Module.Protos;
using UMA.Module.Models;

namespace UMA.Module.Services;

/// <summary>
/// gRPC service implementation for UMA (Universal Money Address) protocol
/// Provides cross-VASP payment capabilities via Lightning Network
/// </summary>
public class UMAGrpcService : Protos.UMAService.UMAServiceBase
{
    private readonly IUMAService _umaService;
    private readonly ILogger<UMAGrpcService> _logger;

    public UMAGrpcService(IUMAService umaService, ILogger<UMAGrpcService> logger)
    {
        _umaService = umaService;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = result.IsHealthy,
                Version = result.Version,
                Timestamp = result.Timestamp.ToString("O"),
                UmaProtocolVersion = result.UmaProtocolVersion
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<ResolveUMAAddressResponse> ResolveUMAAddress(ResolveUMAAddressRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.ResolveUMAAddressAsync(
                new ResolveAddressRequest(
                    request.UmaAddress,
                    request.SenderVaspDomain,
                    request.Nonce,
                    request.Signature,
                    request.Timestamp
                ),
                context.CancellationToken
            );

            var response = new ResolveUMAAddressResponse
            {
                Success = result.Success,
                ReceiverUma = result.ReceiverUma ?? "",
                ReceiverVaspDomain = result.ReceiverVaspDomain ?? "",
                MinSendableSats = result.MinSendableSats,
                MaxSendableSats = result.MaxSendableSats,
                CallbackUrl = result.CallbackUrl ?? "",
                KycStatus = result.KycStatus,
                UmaVersion = result.UmaVersion ?? "",
                ComplianceProvider = result.ComplianceProvider ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.Currencies != null)
            {
                foreach (var currency in result.Currencies)
                {
                    response.Currencies.Add(new CurrencyOption
                    {
                        Code = currency.Code,
                        Name = currency.Name,
                        Symbol = currency.Symbol,
                        Decimals = currency.Decimals,
                        ExchangeRateToSats = currency.ExchangeRateToSats,
                        MinSendable = currency.MinSendable,
                        MaxSendable = currency.MaxSendable
                    });
                }
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ResolveUMAAddress failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ResolveUMAAddress failed: {ex.Message}"));
        }
    }

    public override async Task<ValidateUMAAddressResponse> ValidateUMAAddress(ValidateUMAAddressRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.ValidateUMAAddressAsync(request.UmaAddress, context.CancellationToken);
            return new ValidateUMAAddressResponse
            {
                IsValid = result.IsValid,
                Username = result.Username ?? "",
                Domain = result.Domain ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ValidateUMAAddress failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateUMAAddress failed: {ex.Message}"));
        }
    }

    public override async Task<LookupUMAAddressResponse> LookupUMAAddress(LookupUMAAddressRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.LookupUMAAddressAsync(
                request.UmaAddress,
                request.IncludeVaspInfo,
                context.CancellationToken
            );

            var response = new LookupUMAAddressResponse
            {
                Success = result.Success,
                UmaAddress = result.UmaAddress ?? "",
                VaspDomain = result.VaspDomain ?? "",
                IsActive = result.IsActive,
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.VaspInfo != null)
            {
                response.VaspInfo = new VASPInfo
                {
                    VaspId = result.VaspInfo.VaspId,
                    Domain = result.VaspInfo.Domain,
                    Name = result.VaspInfo.Name,
                    PublicKey = result.VaspInfo.PublicKey,
                    SigningKey = result.VaspInfo.SigningKey,
                    EncryptionKey = result.VaspInfo.EncryptionKey,
                    Lei = result.VaspInfo.Lei ?? "",
                    ComplianceProvider = result.VaspInfo.ComplianceProvider ?? "",
                    CallbackUrl = result.VaspInfo.CallbackUrl,
                    IsVerified = result.VaspInfo.IsVerified,
                    RegisteredAt = result.VaspInfo.RegisteredAt.ToString("O")
                };
                response.VaspInfo.SupportedCurrencies.AddRange(result.VaspInfo.SupportedCurrencies);
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "LookupUMAAddress failed");
            throw new RpcException(new Status(StatusCode.Internal, $"LookupUMAAddress failed: {ex.Message}"));
        }
    }

    public override async Task<CreatePaymentRequestResponse> CreatePaymentRequest(CreatePaymentRequestRequest request, ServerCallContext context)
    {
        try
        {

            TravelRuleData? travelRuleInfo = null;
            if (request.TravelRuleInfo != null)
            {
                travelRuleInfo = new TravelRuleData
                {
                    OriginatorName = request.TravelRuleInfo.OriginatorName,
                    OriginatorAccountNumber = request.TravelRuleInfo.OriginatorAccountNumber,
                    OriginatorAddress = request.TravelRuleInfo.OriginatorAddress,
                    OriginatorCountry = request.TravelRuleInfo.OriginatorCountry,
                    OriginatorDateOfBirth = request.TravelRuleInfo.OriginatorDateOfBirth,
                    OriginatorPlaceOfBirth = request.TravelRuleInfo.OriginatorPlaceOfBirth,
                    BeneficiaryName = request.TravelRuleInfo.BeneficiaryName,
                    BeneficiaryAccountNumber = request.TravelRuleInfo.BeneficiaryAccountNumber,
                    BeneficiaryAddress = request.TravelRuleInfo.BeneficiaryAddress,
                    BeneficiaryCountry = request.TravelRuleInfo.BeneficiaryCountry,
                    OriginatingVaspName = request.TravelRuleInfo.OriginatingVaspName,
                    OriginatingVaspLei = request.TravelRuleInfo.OriginatingVaspLei,
                    BeneficiaryVaspName = request.TravelRuleInfo.BeneficiaryVaspName,
                    BeneficiaryVaspLei = request.TravelRuleInfo.BeneficiaryVaspLei
                };
            }

            var result = await _umaService.CreatePaymentRequestAsync(
                new CreatePaymentRequestInput(
                    request.ReceiverUma,
                    request.SenderUma,
                    request.Amount,
                    request.Currency,
                    request.ReceivingCurrency,
                    request.PayerIdentifier,
                    request.PayerName,
                    request.PayerEmail,
                    travelRuleInfo,
                    request.Comment,
                    request.Metadata.ToDictionary(x => x.Key, x => x.Value)
                ),
                context.CancellationToken
            );

            return new CreatePaymentRequestResponse
            {
                Success = result.Success,
                PaymentRequestId = result.PaymentRequestId ?? "",
                Bolt11Invoice = result.Bolt11Invoice ?? "",
                AmountSats = result.AmountSats,
                ReceivingCurrency = result.ReceivingCurrency ?? "",
                ExchangeRate = result.ExchangeRate,
                ExpiresAt = result.ExpiresAt,
                PaymentHash = result.PaymentHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreatePaymentRequest failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreatePaymentRequest failed: {ex.Message}"));
        }
    }

    public override async Task<GetPaymentRequestResponse> GetPaymentRequest(GetPaymentRequestRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetPaymentRequestAsync(request.PaymentRequestId, context.CancellationToken);
            return new GetPaymentRequestResponse
            {
                Success = result.Success,
                PaymentRequestId = result.PaymentRequestId ?? "",
                ReceiverUma = result.ReceiverUma ?? "",
                SenderUma = result.SenderUma ?? "",
                Amount = result.Amount,
                Currency = result.Currency ?? "",
                Status = result.Status ?? "",
                Bolt11Invoice = result.Bolt11Invoice ?? "",
                CreatedAt = result.CreatedAt,
                ExpiresAt = result.ExpiresAt,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetPaymentRequest failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPaymentRequest failed: {ex.Message}"));
        }
    }

    public override async Task<ExecutePaymentResponse> ExecutePayment(ExecutePaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.ExecutePaymentAsync(
                new ExecutePaymentInput(
                    request.PaymentRequestId,
                    request.Bolt11Invoice,
                    request.MaxFeeSats,
                    request.TimeoutSeconds
                ),
                context.CancellationToken
            );

            return new ExecutePaymentResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId ?? "",
                PaymentHash = result.PaymentHash ?? "",
                Preimage = result.Preimage ?? "",
                AmountPaidSats = result.AmountPaidSats,
                FeePaidSats = result.FeePaidSats,
                Status = result.Status ?? "",
                SettledAt = result.SettledAt,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecutePayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecutePayment failed: {ex.Message}"));
        }
    }

    public override async Task<GetPaymentStatusResponse> GetPaymentStatus(GetPaymentStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetPaymentStatusAsync(
                request.PaymentId,
                string.IsNullOrEmpty(request.PaymentHash) ? null : request.PaymentHash,
                context.CancellationToken
            );

            return new GetPaymentStatusResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId ?? "",
                PaymentHash = result.PaymentHash ?? "",
                Status = result.Status ?? "",
                AmountSats = result.AmountSats,
                FeeSats = result.FeeSats,
                CreatedAt = result.CreatedAt,
                SettledAt = result.SettledAt,
                Preimage = result.Preimage ?? "",
                FailureReason = result.FailureReason ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetPaymentStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPaymentStatus failed: {ex.Message}"));
        }
    }

    public override async Task<SubmitTravelRuleDataResponse> SubmitTravelRuleData(SubmitTravelRuleDataRequest request, ServerCallContext context)
    {
        try
        {

            var travelRuleInfo = new TravelRuleData
            {
                OriginatorName = request.TravelRuleInfo.OriginatorName,
                OriginatorAccountNumber = request.TravelRuleInfo.OriginatorAccountNumber,
                OriginatorAddress = request.TravelRuleInfo.OriginatorAddress,
                OriginatorCountry = request.TravelRuleInfo.OriginatorCountry,
                OriginatorDateOfBirth = request.TravelRuleInfo.OriginatorDateOfBirth,
                OriginatorPlaceOfBirth = request.TravelRuleInfo.OriginatorPlaceOfBirth,
                BeneficiaryName = request.TravelRuleInfo.BeneficiaryName,
                BeneficiaryAccountNumber = request.TravelRuleInfo.BeneficiaryAccountNumber,
                BeneficiaryAddress = request.TravelRuleInfo.BeneficiaryAddress,
                BeneficiaryCountry = request.TravelRuleInfo.BeneficiaryCountry,
                OriginatingVaspName = request.TravelRuleInfo.OriginatingVaspName,
                OriginatingVaspLei = request.TravelRuleInfo.OriginatingVaspLei,
                BeneficiaryVaspName = request.TravelRuleInfo.BeneficiaryVaspName,
                BeneficiaryVaspLei = request.TravelRuleInfo.BeneficiaryVaspLei
            };

            var result = await _umaService.SubmitTravelRuleDataAsync(
                new SubmitTravelRuleInput(
                    request.PaymentId,
                    travelRuleInfo,
                    string.IsNullOrEmpty(request.ComplianceProvider) ? null : request.ComplianceProvider
                ),
                context.CancellationToken
            );

            return new SubmitTravelRuleDataResponse
            {
                Success = result.Success,
                ComplianceId = result.ComplianceId ?? "",
                Status = result.Status ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SubmitTravelRuleData failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SubmitTravelRuleData failed: {ex.Message}"));
        }
    }

    public override async Task<GetTravelRuleStatusResponse> GetTravelRuleStatus(GetTravelRuleStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetTravelRuleStatusAsync(
                request.PaymentId,
                string.IsNullOrEmpty(request.ComplianceId) ? null : request.ComplianceId,
                context.CancellationToken
            );

            var response = new GetTravelRuleStatusResponse
            {
                Success = result.Success,
                ComplianceId = result.ComplianceId ?? "",
                Status = result.Status ?? "",
                IsCompliant = result.IsCompliant,
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.ComplianceFlags != null)
            {
                response.ComplianceFlags.AddRange(result.ComplianceFlags);
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetTravelRuleStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetTravelRuleStatus failed: {ex.Message}"));
        }
    }

    public override async Task<RegisterVASPResponse> RegisterVASP(RegisterVASPRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.RegisterVASPAsync(
                new RegisterVASPInput(
                    request.Domain,
                    request.Name,
                    request.PublicKey,
                    request.SigningKey,
                    request.EncryptionKey,
                    string.IsNullOrEmpty(request.Lei) ? null : request.Lei,
                    request.SupportedCurrencies.ToList(),
                    string.IsNullOrEmpty(request.ComplianceProvider) ? null : request.ComplianceProvider,
                    request.CallbackUrl
                ),
                context.CancellationToken
            );

            return new RegisterVASPResponse
            {
                Success = result.Success,
                VaspId = result.VaspId ?? "",
                Domain = result.Domain ?? "",
                RegisteredAt = result.RegisteredAt ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RegisterVASP failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterVASP failed: {ex.Message}"));
        }
    }

    public override async Task<GetVASPInfoResponse> GetVASPInfo(GetVASPInfoRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetVASPInfoAsync(
                string.IsNullOrEmpty(request.Domain) ? null : request.Domain,
                string.IsNullOrEmpty(request.VaspId) ? null : request.VaspId,
                context.CancellationToken
            );

            var response = new GetVASPInfoResponse
            {
                Success = result.Success,
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.VaspInfo != null)
            {
                response.VaspInfo = new VASPInfo
                {
                    VaspId = result.VaspInfo.VaspId,
                    Domain = result.VaspInfo.Domain,
                    Name = result.VaspInfo.Name,
                    PublicKey = result.VaspInfo.PublicKey,
                    SigningKey = result.VaspInfo.SigningKey,
                    EncryptionKey = result.VaspInfo.EncryptionKey,
                    Lei = result.VaspInfo.Lei ?? "",
                    ComplianceProvider = result.VaspInfo.ComplianceProvider ?? "",
                    CallbackUrl = result.VaspInfo.CallbackUrl,
                    IsVerified = result.VaspInfo.IsVerified,
                    RegisteredAt = result.VaspInfo.RegisteredAt.ToString("O")
                };
                response.VaspInfo.SupportedCurrencies.AddRange(result.VaspInfo.SupportedCurrencies);
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetVASPInfo failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetVASPInfo failed: {ex.Message}"));
        }
    }

    public override async Task<VerifyVASPSignatureResponse> VerifyVASPSignature(VerifyVASPSignatureRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.VerifyVASPSignatureAsync(
                new VerifySignatureInput(
                    request.Domain,
                    request.Message,
                    request.Signature,
                    request.Timestamp
                ),
                context.CancellationToken
            );

            return new VerifyVASPSignatureResponse
            {
                Success = result.Success,
                IsValid = result.IsValid,
                VaspId = result.VaspId ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "VerifyVASPSignature failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyVASPSignature failed: {ex.Message}"));
        }
    }

    public override async Task<GetSupportedCurrenciesResponse> GetSupportedCurrencies(GetSupportedCurrenciesRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetSupportedCurrenciesAsync(
                string.IsNullOrEmpty(request.VaspDomain) ? null : request.VaspDomain,
                context.CancellationToken
            );

            var response = new GetSupportedCurrenciesResponse
            {
                Success = result.Success,
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.Currencies != null)
            {
                foreach (var currency in result.Currencies)
                {
                    response.Currencies.Add(new CurrencyOption
                    {
                        Code = currency.Code,
                        Name = currency.Name,
                        Symbol = currency.Symbol,
                        Decimals = currency.Decimals,
                        ExchangeRateToSats = currency.ExchangeRateToSats,
                        MinSendable = currency.MinSendable,
                        MaxSendable = currency.MaxSendable
                    });
                }
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetSupportedCurrencies failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetSupportedCurrencies failed: {ex.Message}"));
        }
    }

    public override async Task<GetExchangeRateResponse> GetExchangeRate(GetExchangeRateRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetExchangeRateAsync(
                request.FromCurrency,
                request.ToCurrency,
                request.Amount,
                context.CancellationToken
            );

            return new GetExchangeRateResponse
            {
                Success = result.Success,
                FromCurrency = result.FromCurrency ?? "",
                ToCurrency = result.ToCurrency ?? "",
                Rate = result.Rate,
                ConvertedAmount = result.ConvertedAmount,
                Timestamp = result.Timestamp,
                ExpiresAt = result.ExpiresAt,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetExchangeRate failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetExchangeRate failed: {ex.Message}"));
        }
    }

    public override async Task<CreateInvoiceResponse> CreateInvoice(CreateInvoiceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.CreateInvoiceAsync(
                new CreateInvoiceInput(
                    request.AmountSats,
                    string.IsNullOrEmpty(request.Description) ? null : request.Description,
                    string.IsNullOrEmpty(request.DescriptionHash) ? null : request.DescriptionHash,
                    request.ExpirySeconds,
                    string.IsNullOrEmpty(request.FallbackAddress) ? null : request.FallbackAddress,
                    request.Metadata.ToDictionary(x => x.Key, x => x.Value)
                ),
                context.CancellationToken
            );

            return new CreateInvoiceResponse
            {
                Success = result.Success,
                Bolt11Invoice = result.Bolt11Invoice ?? "",
                PaymentHash = result.PaymentHash ?? "",
                ExpiresAt = result.ExpiresAt,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateInvoice failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateInvoice failed: {ex.Message}"));
        }
    }

    public override async Task<DecodeInvoiceResponse> DecodeInvoice(DecodeInvoiceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.DecodeInvoiceAsync(request.Bolt11Invoice, context.CancellationToken);

            return new DecodeInvoiceResponse
            {
                Success = result.Success,
                PaymentHash = result.PaymentHash ?? "",
                AmountSats = result.AmountSats,
                Description = result.Description ?? "",
                Destination = result.Destination ?? "",
                Timestamp = result.Timestamp,
                Expiry = result.Expiry,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "DecodeInvoice failed");
            throw new RpcException(new Status(StatusCode.Internal, $"DecodeInvoice failed: {ex.Message}"));
        }
    }

    public override async Task<RegisterTransactionResponse> RegisterTransactionWithCompliance(RegisterTransactionRequest request, ServerCallContext context)
    {
        try
        {

            TravelRuleData? travelRuleInfo = null;
            if (request.TravelRuleInfo != null)
            {
                travelRuleInfo = new TravelRuleData
                {
                    OriginatorName = request.TravelRuleInfo.OriginatorName,
                    OriginatorAccountNumber = request.TravelRuleInfo.OriginatorAccountNumber,
                    OriginatorAddress = request.TravelRuleInfo.OriginatorAddress,
                    OriginatorCountry = request.TravelRuleInfo.OriginatorCountry,
                    OriginatorDateOfBirth = request.TravelRuleInfo.OriginatorDateOfBirth,
                    OriginatorPlaceOfBirth = request.TravelRuleInfo.OriginatorPlaceOfBirth,
                    BeneficiaryName = request.TravelRuleInfo.BeneficiaryName,
                    BeneficiaryAccountNumber = request.TravelRuleInfo.BeneficiaryAccountNumber,
                    BeneficiaryAddress = request.TravelRuleInfo.BeneficiaryAddress,
                    BeneficiaryCountry = request.TravelRuleInfo.BeneficiaryCountry,
                    OriginatingVaspName = request.TravelRuleInfo.OriginatingVaspName,
                    OriginatingVaspLei = request.TravelRuleInfo.OriginatingVaspLei,
                    BeneficiaryVaspName = request.TravelRuleInfo.BeneficiaryVaspName,
                    BeneficiaryVaspLei = request.TravelRuleInfo.BeneficiaryVaspLei
                };
            }

            var result = await _umaService.RegisterTransactionWithComplianceAsync(
                new RegisterTransactionInput(
                    request.PaymentId,
                    request.PaymentHash,
                    request.SenderUma,
                    request.ReceiverUma,
                    request.AmountSats,
                    request.Currency,
                    travelRuleInfo,
                    string.IsNullOrEmpty(request.ComplianceProvider) ? null : request.ComplianceProvider
                ),
                context.CancellationToken
            );

            return new RegisterTransactionResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId ?? "",
                ComplianceStatus = result.ComplianceStatus ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RegisterTransactionWithCompliance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterTransactionWithCompliance failed: {ex.Message}"));
        }
    }

    public override async Task<GetComplianceReportResponse> GetComplianceReport(GetComplianceReportRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _umaService.GetComplianceReportAsync(
                string.IsNullOrEmpty(request.TransactionId) ? null : request.TransactionId,
                string.IsNullOrEmpty(request.PaymentId) ? null : request.PaymentId,
                context.CancellationToken
            );

            var response = new GetComplianceReportResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId ?? "",
                ComplianceStatus = result.ComplianceStatus ?? "",
                IsCompliant = result.IsCompliant,
                ReportUrl = result.ReportUrl ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };

            if (result.Checks != null)
            {
                foreach (var check in result.Checks)
                {
                    response.Checks.Add(new ComplianceCheck
                    {
                        CheckType = check.CheckType,
                        Status = check.Status,
                        Result = check.Result,
                        Timestamp = check.Timestamp.ToString("O")
                    });
                }
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetComplianceReport failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetComplianceReport failed: {ex.Message}"));
        }
    }
}
