using Fabric.Data.Protos.Omniversal;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class SettlementIntegrationService : ISettlementIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<SettlementIntegrationService> _logger;

    public SettlementIntegrationService(IConfiguration configuration, ILogger<SettlementIntegrationService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<SettlementOrderResponse> ExecuteSettlementAsync(SettlementOrderRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Executing settlement for UETR: {UETR}, Amount: {Amount} {Currency}", 
                request.Uetr, request.Amount, request.Currency);

            var response = new SettlementOrderResponse
            {
                CorrelationId = request.CorrelationId,
                SettlementId = Guid.NewGuid().ToString(),
                Status = "PROCESSING",
                Uetr = request.Uetr,
                Trn = request.Trn,
                SettlementTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };

            var mt103 = GenerateMT103Message(request);
            response.Metadata["mt103"] = mt103;

            var pacs008 = GeneratePACS008Message(request);
            response.Metadata["pacs008"] = pacs008;

            await Task.Delay(request.FlashSettlement ? 100 : 500, ct);

            response.LedgerEntries.Add($"DEBIT:{request.OriginatorAccount}:{request.Amount}:{request.Currency}");
            response.LedgerEntries.Add($"CREDIT:{request.BeneficiaryAccount}:{request.Amount}:{request.Currency}");

            response.SwiftAck = $"ACK-{request.Uetr}-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}";

            if (request.FlashSettlement)
            {
                response.Status = "SETTLED";
                _logger.LogInformation("Flash settlement completed for UETR: {UETR}", request.Uetr);
            }
            else
            {
                response.Status = "PENDING";
                _logger.LogInformation("Standard settlement initiated for UETR: {UETR}", request.Uetr);
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Settlement execution failed for UETR: {UETR}", request.Uetr);
            return new SettlementOrderResponse
            {
                CorrelationId = request.CorrelationId,
                Status = "FAILED",
                ErrorMessage = ex.Message
            };
        }
    }

    private string GenerateMT103Message(SettlementOrderRequest request)
    {
        return $@"{{1:F01KORENETXXAXXX0000000000}}
{{2:I103KORENETXXXXN}}
{{3:{{108:{request.Trn}}}{{121:{request.Uetr}}}}}
{{4:
:20:{request.Trn}
:23B:CRED
:32A:{DateTime.UtcNow:yyMMdd}{request.Currency}{request.Amount:F2}
:50K:{request.OriginatorAccount}
:59:/{request.BeneficiaryAccount}
{request.BeneficiaryName}
:71A:SHA
:72:/BNF/PAYMENT FOR SERVICES
-}}";
    }

    private string GeneratePACS008Message(SettlementOrderRequest request)
    {
        return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{request.Trn}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{request.Trn}</InstrId>
        <EndToEndId>{request.Uetr}</EndToEndId>
        <UETR>{request.Uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount}</IntrBkSttlmAmt>
      <Dbtr>
        <Nm>{request.OriginatorAccount}</Nm>
      </Dbtr>
      <Cdtr>
        <Nm>{request.BeneficiaryName}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{request.BeneficiaryAccount}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
    }
}
