using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    public partial class BankBridgeController
    {
        private object? InvokeRetrieve(string actionName, BankBridgeDocumentRequest request)
        {
            return actionName switch
            {
                "mt103" => (RetrieveMt103(request) as OkObjectResult)?.Value,
                "mt910" => (RetrieveMt910(request) as OkObjectResult)?.Value,
                "mt950" => (RetrieveMt950(request) as OkObjectResult)?.Value,
                "pop" => (RetrievePop(request) as OkObjectResult)?.Value,
                "settlement" => (RetrieveSettlementConfirmation(request) as OkObjectResult)?.Value,
                "statement" => (RetrieveStatementExtract(request) as OkObjectResult)?.Value,
                "ack" => (RetrieveAckReply(request) as OkObjectResult)?.Value,
                "pain001" => (RetrievePain001(request) as OkObjectResult)?.Value,
                "pain002" => (RetrievePain002(request) as OkObjectResult)?.Value,
                "pacs008" => (RetrievePacs008(request) as OkObjectResult)?.Value,
                "pacs002" => (RetrievePacs002(request) as OkObjectResult)?.Value,
                _ => null,
            };
        }

        private static string BuildPain001Xml(BankSideContext ctx, BankBridgeDocumentRequest request, string currency)
        {
            var msgId = request.TransactionRef ?? request.KoreId;
            var uetr = request.Uetr ?? Guid.NewGuid().ToString();
            return $"""
                <?xml version="1.0" encoding="UTF-8"?>
                <Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
                  <CstmrCdtTrfInitn>
                    <GrpHdr>
                      <MsgId>{msgId}</MsgId>
                      <CreDtTm>{DateTime.UtcNow:O}</CreDtTm>
                      <NbOfTxs>1</NbOfTxs>
                      <CtrlSum>{request.Amount}</CtrlSum>
                      <InitgPty><Nm>{ctx.AccountName}</Nm></InitgPty>
                    </GrpHdr>
                    <PmtInf>
                      <PmtInfId>{msgId}-PMT</PmtInfId>
                      <PmtMtd>TRF</PmtMtd>
                      <ReqdExctnDt>{(request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"))}</ReqdExctnDt>
                      <Dbtr><Nm>{request.SenderName ?? ctx.AccountName}</Nm></Dbtr>
                      <DbtrAcct><Id><IBAN>{request.SenderAccount ?? ctx.AccountNumber}</IBAN></Id></DbtrAcct>
                      <DbtrAgt><FinInstnId><BICFI>{request.SenderBic ?? ctx.Bic}</BICFI></FinInstnId></DbtrAgt>
                      <CdtTrfTxInf>
                        <PmtId><EndToEndId>{request.Reference ?? request.KoreId}</EndToEndId><UETR>{uetr}</UETR></PmtId>
                        <Amt><InstdAmt Ccy="{currency}">{request.Amount}</InstdAmt></Amt>
                        <CdtrAgt><FinInstnId><BICFI>{request.ReceiverBic}</BICFI></FinInstnId></CdtrAgt>
                        <Cdtr><Nm>{request.BeneficiaryName}</Nm></Cdtr>
                        <CdtrAcct><Id><IBAN>{request.BeneficiaryAccount}</IBAN></Id></CdtrAcct>
                      </CdtTrfTxInf>
                    </PmtInf>
                  </CstmrCdtTrfInitn>
                </Document>
                """;
        }

        private static string BuildPacs008Xml(BankSideContext ctx, BankBridgeDocumentRequest request, string currency)
        {
            var msgId = $"PACS008-{request.KoreId}";
            var uetr = request.Uetr ?? Guid.NewGuid().ToString();
            return $"""
                <?xml version="1.0" encoding="UTF-8"?>
                <Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
                  <FIToFICstmrCdtTrf>
                    <GrpHdr>
                      <MsgId>{msgId}</MsgId>
                      <CreDtTm>{DateTime.UtcNow:O}</CreDtTm>
                      <NbOfTxs>1</NbOfTxs>
                      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
                    </GrpHdr>
                    <CdtTrfTxInf>
                      <PmtId><EndToEndId>{request.Reference ?? request.KoreId}</EndToEndId><UETR>{uetr}</UETR></PmtId>
                      <IntrBkSttlmAmt Ccy="{currency}">{request.Amount}</IntrBkSttlmAmt>
                      <InstgAgt><FinInstnId><BICFI>{request.SenderBic ?? ctx.Bic}</BICFI></FinInstnId></InstgAgt>
                      <InstdAgt><FinInstnId><BICFI>{request.ReceiverBic}</BICFI></FinInstnId></InstdAgt>
                      <Dbtr><Nm>{request.SenderName ?? ctx.AccountName}</Nm></Dbtr>
                      <Cdtr><Nm>{request.BeneficiaryName}</Nm></Cdtr>
                    </CdtTrfTxInf>
                  </FIToFICstmrCdtTrf>
                </Document>
                """;
        }

        private object BuildSideDocumentBundle(BankBridgeDocumentRequest request, string side)
        {
            request.BankSide = side;
            var connector = side == "sender"
                ? ResolveBankFromBic(request.SenderBic).Connector
                : ResolveBankFromBic(request.ReceiverBic).Connector;

            return new
            {
                bankSide = side,
                bankConnector = connector,
                documents = new
                {
                    proofOfPayment = InvokeRetrieve("pop", request),
                    mt103Confirmation = InvokeRetrieve("mt103", request),
                    mt910Confirmation = InvokeRetrieve("mt910", request),
                    mt950Statement = InvokeRetrieve("mt950", request),
                    settlementConfirmation = InvokeRetrieve("settlement", request),
                    statementExtract = InvokeRetrieve("statement", request),
                    ackReply = InvokeRetrieve("ack", request),
                    pain001Initiation = InvokeRetrieve("pain001", request),
                    pain002Status = InvokeRetrieve("pain002", request),
                    pacs008Instruction = InvokeRetrieve("pacs008", request),
                    pacs002Status = InvokeRetrieve("pacs002", request),
                }
            };
        }

        /// <summary>
        /// MT910, MT950, settlement confirmation, statement extract only (both bank sides).
        /// </summary>
        private object BuildCoreSideDocumentBundle(BankBridgeDocumentRequest request, string side)
        {
            request.BankSide = side;
            var connector = side == "sender"
                ? ResolveBankFromBic(request.SenderBic).Connector
                : ResolveBankFromBic(request.ReceiverBic).Connector;

            return new
            {
                bankSide = side,
                bankConnector = connector,
                documents = new
                {
                    mt910Confirmation = InvokeRetrieve("mt910", request),
                    mt950Statement = InvokeRetrieve("mt950", request),
                    settlementConfirmation = InvokeRetrieve("settlement", request),
                    statementExtract = InvokeRetrieve("statement", request),
                }
            };
        }

        /// <summary>
        /// Bilateral core bank documents: MT910 + MT950 + settlement confirmation + statement extract.
        /// Sender (ordering) and receiver (beneficiary) branded via bank API perspective.
        /// </summary>
        [HttpPost("core-bank-documents/bilateral-retrieve")]
        [AllowAnonymous]
        public IActionResult CoreBankDocumentsBilateralRetrieve([FromBody] BankBridgeDocumentRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Uetr) || string.IsNullOrWhiteSpace(request.KoreId))
            {
                return BadRequest(new { success = false, error = "Uetr and KoreId are required" });
            }

            _logger.LogInformation("Core bank documents bilateral retrieve UETR: {Uetr}", request.Uetr);

            var senderBank = BuildCoreSideDocumentBundle(request, "sender");
            var receiverBank = BuildCoreSideDocumentBundle(request, "receiver");
            var packId = $"CORE-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var payloadJson = JsonSerializer.Serialize(new { senderBank, receiverBank });

            return Ok(new
            {
                success = true,
                documentType = "CORE_BANK_DOCUMENTS_BILATERAL_PACK",
                unifiedPackId = packId,
                corePackId = packId,
                uetr = request.Uetr,
                koreId = request.KoreId,
                retrievalMode = "LIVE_BANKBRIDGE_CORE_API",
                coreDocumentTypes = new[] { "mt910Confirmation", "mt950Statement", "settlementConfirmation", "statementExtract" },
                sovereignStack = new
                {
                    lickVersion = "V6",
                    quantumHandshake = "QU.E.S.T-v1.0.0",
                    authority = "KoreNet Sovereign Authority",
                    status = "STAMPED_AND_SEALED"
                },
                senderBank,
                receiverBank,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge",
                unifiedSovereignSeal = BuildSovereignSeal(packId, request.KoreId, request.Uetr, payloadJson)
            });
        }

        /// <summary>
        /// pain.001 Customer Credit Transfer Initiation (bank-branded, per side).
        /// </summary>
        [HttpPost("pain001/retrieve")]
        [AllowAnonymous]
        public IActionResult RetrievePain001([FromBody] BankBridgeDocumentRequest request)
        {
            _logger.LogInformation("Retrieving pain.001 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);
            var docId = $"PAIN001-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var ctx = ResolveBankSideContext(request);
            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;
            var isoXml = BuildPain001Xml(ctx, request, currency);
            var body = new
            {
                success = true,
                documentType = "PAIN001_CUSTOMER_CREDIT_TRANSFER_INITIATION",
                documentId = docId,
                bankSide = ctx.BankSide,
                uetr = request.Uetr,
                koreId = request.KoreId,
                messageType = "pain.001.001.09",
                issuedBy = ctx.Bank.BankName,
                bankStamp = ctx.Bank.Stamp,
                bankConnector = ctx.Bank.Connector,
                originalMessageId = request.TransactionRef ?? request.KoreId,
                groupStatus = "ACTC",
                transactionStatus = "ACTC",
                amount = request.Amount,
                currency,
                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                status = "INITIATION_PREPARED",
                iso20022Xml = isoXml,
                sovereignMode = true,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge"
            };
            var payloadJson = JsonSerializer.Serialize(body);
            return Ok(new
            {
                body.success,
                body.documentType,
                body.documentId,
                body.bankSide,
                body.uetr,
                body.koreId,
                body.messageType,
                body.issuedBy,
                body.bankStamp,
                body.bankConnector,
                body.originalMessageId,
                body.groupStatus,
                body.transactionStatus,
                body.amount,
                body.currency,
                body.valueDate,
                body.status,
                body.iso20022Xml,
                body.sovereignMode,
                body.issuedAt,
                body.service,
                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)
            });
        }

        /// <summary>
        /// pacs.008 FI Customer Credit Transfer (bank-branded, per side).
        /// </summary>
        [HttpPost("pacs008/retrieve")]
        [AllowAnonymous]
        public IActionResult RetrievePacs008([FromBody] BankBridgeDocumentRequest request)
        {
            _logger.LogInformation("Retrieving pacs.008 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);
            var docId = $"PACS008-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var ctx = ResolveBankSideContext(request);
            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;
            var isoXml = BuildPacs008Xml(ctx, request, currency);
            var body = new
            {
                success = true,
                documentType = "PACS008_FI_CREDIT_TRANSFER",
                documentId = docId,
                bankSide = ctx.BankSide,
                uetr = request.Uetr,
                koreId = request.KoreId,
                messageType = "pacs.008.001.08",
                issuedBy = ctx.Bank.BankName,
                bankStamp = ctx.Bank.Stamp,
                bankConnector = ctx.Bank.Connector,
                originalMessageId = request.TransactionRef ?? request.KoreId,
                groupStatus = "ACSP",
                transactionStatus = "ACSP",
                settlementMethod = "CLRG",
                amount = request.Amount,
                currency,
                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                status = "SETTLEMENT_INSTRUCTION_ISSUED",
                iso20022Xml = isoXml,
                sovereignMode = true,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge"
            };
            var payloadJson = JsonSerializer.Serialize(body);
            return Ok(new
            {
                body.success,
                body.documentType,
                body.documentId,
                body.bankSide,
                body.uetr,
                body.koreId,
                body.messageType,
                body.issuedBy,
                body.bankStamp,
                body.bankConnector,
                body.originalMessageId,
                body.groupStatus,
                body.transactionStatus,
                body.settlementMethod,
                body.amount,
                body.currency,
                body.valueDate,
                body.status,
                body.iso20022Xml,
                body.sovereignMode,
                body.issuedAt,
                body.service,
                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)
            });
        }

        /// <summary>
        /// pain.002 Customer Payment Status Report (bank-branded, per side).
        /// </summary>
        [HttpPost("pain002/retrieve")]
        [AllowAnonymous]
        public IActionResult RetrievePain002([FromBody] BankBridgeDocumentRequest request)
        {
            _logger.LogInformation("Retrieving pain.002 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);
            var docId = $"PAIN002-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var ctx = ResolveBankSideContext(request);
            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;
            var body = new
            {
                success = true,
                documentType = "PAIN002_CUSTOMER_PAYMENT_STATUS",
                documentId = docId,
                bankSide = ctx.BankSide,
                uetr = request.Uetr,
                koreId = request.KoreId,
                messageType = "pain.002.001.10",
                issuedBy = ctx.Bank.BankName,
                bankStamp = ctx.Bank.Stamp,
                bankConnector = ctx.Bank.Connector,
                originalMessageId = request.TransactionRef ?? request.KoreId,
                groupStatus = "ACCP",
                transactionStatus = "ACTC",
                statusReason = "AcceptedCustomerProfile",
                amount = request.Amount,
                currency,
                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                status = "INITIATION_ACKNOWLEDGED",
                sovereignMode = true,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge"
            };
            var payloadJson = JsonSerializer.Serialize(body);
            return Ok(new
            {
                body.success,
                body.documentType,
                body.documentId,
                body.bankSide,
                body.uetr,
                body.koreId,
                body.messageType,
                body.issuedBy,
                body.bankStamp,
                body.bankConnector,
                body.originalMessageId,
                body.groupStatus,
                body.transactionStatus,
                body.statusReason,
                body.amount,
                body.currency,
                body.valueDate,
                body.status,
                body.sovereignMode,
                body.issuedAt,
                body.service,
                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)
            });
        }

        /// <summary>
        /// pacs.002 FI Payment Status Report (bank-branded, per side).
        /// </summary>
        [HttpPost("pacs002/retrieve")]
        [AllowAnonymous]
        public IActionResult RetrievePacs002([FromBody] BankBridgeDocumentRequest request)
        {
            _logger.LogInformation("Retrieving pacs.002 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);
            var docId = $"PACS002-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var ctx = ResolveBankSideContext(request);
            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;
            var body = new
            {
                success = true,
                documentType = "PACS002_FI_PAYMENT_STATUS",
                documentId = docId,
                bankSide = ctx.BankSide,
                uetr = request.Uetr,
                koreId = request.KoreId,
                messageType = "pacs.002.001.10",
                issuedBy = ctx.Bank.BankName,
                bankStamp = ctx.Bank.Stamp,
                bankConnector = ctx.Bank.Connector,
                originalMessageId = request.TransactionRef ?? request.KoreId,
                groupStatus = "ACCC",
                transactionStatus = "ACCC",
                statusReason = "SettlementCompleted",
                amount = request.Amount,
                currency,
                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                status = "SETTLEMENT_ACKNOWLEDGED",
                sovereignMode = true,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge"
            };
            var payloadJson = JsonSerializer.Serialize(body);
            return Ok(new
            {
                body.success,
                body.documentType,
                body.documentId,
                body.bankSide,
                body.uetr,
                body.koreId,
                body.messageType,
                body.issuedBy,
                body.bankStamp,
                body.bankConnector,
                body.originalMessageId,
                body.groupStatus,
                body.transactionStatus,
                body.statusReason,
                body.amount,
                body.currency,
                body.valueDate,
                body.status,
                body.sovereignMode,
                body.issuedAt,
                body.service,
                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)
            });
        }

        private static object? SafeStackStepValue(IActionResult result) =>
            result switch
            {
                OkObjectResult ok => ok.Value,
                ObjectResult obj => obj.Value,
                _ => null
            };

        private async Task<object?> SafeStackStepAsync(
            Func<Task<IActionResult>> step,
            string stepName,
            List<string> degraded)
        {
            try
            {
                return SafeStackStepValue(await step());
            }
            catch (Exception ex)
            {
                degraded.Add($"{stepName}:{ex.Message}");
                return new { success = false, step = stepName, error = ex.Message };
            }
        }

        /// <summary>
        /// Full sovereign stack: LICK, UV, cross-integration, orchestrator, core bilateral bank pack.
        /// Core docs per side: MT910, MT950, settlement confirmation, statement extract.
        /// </summary>
        [HttpPost("sovereign-stack/full-retrieve")]
        [AllowAnonymous]
        public async Task<IActionResult> SovereignStackFullRetrieve(
            [FromBody] BankBridgeDocumentRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.Uetr) || string.IsNullOrWhiteSpace(request.KoreId))
            {
                return BadRequest(new { success = false, error = "Uetr and KoreId are required" });
            }

            _logger.LogInformation("Sovereign stack full retrieve UETR: {Uetr}", request.Uetr);

            var stackPayload = JsonSerializer.Serialize(new
            {
                request.KoreId,
                request.Uetr,
                request.Amount,
                request.Currency,
                workflow = "4ONE7-BILATERAL"
            });

            var degraded = new List<string>();
            var lickVal = await SafeStackStepAsync(
                () => LickAuthenticate(new { request.KoreId, request.Uetr, payload = stackPayload }, ct),
                "lick",
                degraded);
            var uvVal = await SafeStackStepAsync(
                () => UvVisibility(new { request.KoreId, request.Uetr }, ct),
                "uv",
                degraded);
            var syncVal = await SafeStackStepAsync(
                () => CrossIntegrationSync(new { request.KoreId, request.Uetr }, ct),
                "crossIntegration",
                degraded);
            var orchestratorVal = await SafeStackStepAsync(
                () => OrchestratorExecute(new { request.KoreId, request.Uetr, corridor = "EUR_70M" }, ct),
                "orchestrator",
                degraded);

            object senderBank;
            object receiverBank;
            try
            {
                senderBank = BuildCoreSideDocumentBundle(request, "sender");
                receiverBank = BuildCoreSideDocumentBundle(request, "receiver");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sovereign stack core document bundle failed for UETR {Uetr}", request.Uetr);
                return StatusCode(500, new { success = false, error = "core_document_bundle_failed", detail = ex.Message });
            }

            var unifiedId = $"UNI-STACK-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var bilateralPayload = JsonSerializer.Serialize(new { senderBank, receiverBank });
            var unifiedSeal = BuildSovereignSeal(unifiedId, request.KoreId, request.Uetr, bilateralPayload);

            return Ok(new
            {
                success = true,
                documentType = "SOVEREIGN_STACK_FULL_BILATERAL_PACK",
                unifiedPackId = unifiedId,
                corePackId = unifiedId,
                uetr = request.Uetr,
                koreId = request.KoreId,
                retrievalMode = "LIVE_SOVEREIGN_STACK_API",
                coreDocumentTypes = new[] { "mt910Confirmation", "mt950Statement", "settlementConfirmation", "statementExtract" },
                sovereignStackExecution = new
                {
                    lick = lickVal,
                    uv = uvVal,
                    crossIntegration = syncVal,
                    orchestrator = orchestratorVal,
                    degradedSteps = degraded
                },
                sovereignStack = new
                {
                    lickVersion = "V6",
                    quantumHandshake = "QU.E.S.T-v1.0.0",
                    authority = "KoreNet Sovereign Authority",
                    status = "STAMPED_AND_SEALED"
                },
                senderBank,
                receiverBank,
                issuedAt = DateTime.UtcNow.ToString("O"),
                service = "BankBridge",
                unifiedSovereignSeal = unifiedSeal
            });
        }
    }
}
