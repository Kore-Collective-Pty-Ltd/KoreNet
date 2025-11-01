using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreOrchestrator.Module.Controllers;

/// <summary>
/// </summary>
[ApiController]
[Route("api/openbanking/v3.1")]
[Authorize]
public class OpenBankingController : ControllerBase
{
    private readonly ILogger<OpenBankingController> _logger;

    public OpenBankingController(ILogger<OpenBankingController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// </summary>
    [HttpGet("accounts/{accountId}")]
    [ProducesResponseType(typeof(OpenBankingAccount), 200)]
    public async Task<IActionResult> GetAccount(string accountId)
    {
        _logger.LogInformation("OpenBanking: Get account {AccountId}", accountId);

        var account = new OpenBankingAccount
        {
            AccountId = accountId,
            Currency = "USD",
            AccountType = "Transaction",
            AccountSubType = "CurrentAccount",
            Nickname = "KoreNet Primary Account",
            Account = new List<AccountIdentification>
            {
                new() { SchemeName = "IBAN", Identification = "GB29NWBK60161331926819" },
                new() { SchemeName = "SortCodeAccountNumber", Identification = "60161331926819" }
            }
        };

        return Ok(new { Data = account });
    }

    /// <summary>
    /// </summary>
    [HttpGet("accounts/{accountId}/balances")]
    [ProducesResponseType(typeof(OpenBankingBalance), 200)]
    public async Task<IActionResult> GetAccountBalances(string accountId)
    {
        _logger.LogInformation("OpenBanking: Get balances for account {AccountId}", accountId);

        var balances = new List<OpenBankingBalance>
        {
            new()
            {
                AccountId = accountId,
                CreditDebitIndicator = "Credit",
                Type = "InterimAvailable",
                DateTime = DateTime.UtcNow,
                Amount = new Amount { Amount = "2450000000.00", Currency = "USD" }
            },
            new()
            {
                AccountId = accountId,
                CreditDebitIndicator = "Credit",
                Type = "InterimBooked",
                DateTime = DateTime.UtcNow,
                Amount = new Amount { Amount = "2450000000.00", Currency = "USD" }
            }
        };

        return Ok(new { Data = new { Balance = balances } });
    }

    /// <summary>
    /// </summary>
    [HttpGet("accounts/{accountId}/transactions")]
    [ProducesResponseType(typeof(List<OpenBankingTransaction>), 200)]
    public async Task<IActionResult> GetAccountTransactions(
        string accountId,
        [FromQuery] DateTime? fromBookingDateTime,
        [FromQuery] DateTime? toBookingDateTime)
    {
        _logger.LogInformation("OpenBanking: Get transactions for account {AccountId}", accountId);

        var transactions = Enumerable.Range(1, 10).Select(i => new OpenBankingTransaction
        {
            AccountId = accountId,
            TransactionId = $"TXN-{Guid.NewGuid().ToString()[..8]}",
            CreditDebitIndicator = i % 2 == 0 ? "Credit" : "Debit",
            Status = "Booked",
            BookingDateTime = DateTime.UtcNow.AddDays(-i),
            ValueDateTime = DateTime.UtcNow.AddDays(-i),
            Amount = new Amount
            {
                Amount = Random.Shared.Next(1000, 100000).ToString("F2"),
                Currency = "USD"
            },
            TransactionInformation = $"Transaction {i}",
            BankTransactionCode = new BankTransactionCode
            {
                Code = "ReceivedCreditTransfer",
                SubCode = "DomesticCreditTransfer"
            }
        }).ToList();

        return Ok(new { Data = new { Transaction = transactions } });
    }

    /// <summary>
    /// </summary>
    [HttpPost("domestic-payments")]
    [ProducesResponseType(typeof(OpenBankingPaymentResponse), 201)]
    public async Task<IActionResult> InitiateDomesticPayment(
        [FromBody] OpenBankingPaymentRequest request)
    {
        _logger.LogInformation("OpenBanking: Initiate domestic payment");

        var response = new OpenBankingPaymentResponse
        {
            DomesticPaymentId = Guid.NewGuid().ToString(),
            ConsentId = request.Data.ConsentId,
            Status = "AcceptedSettlementInProcess",
            CreationDateTime = DateTime.UtcNow,
            StatusUpdateDateTime = DateTime.UtcNow,
            Initiation = request.Data.Initiation
        };

        return CreatedAtAction(nameof(GetPaymentStatus), new { paymentId = response.DomesticPaymentId }, new { Data = response });
    }

    /// <summary>
    /// </summary>
    [HttpGet("domestic-payments/{paymentId}")]
    [ProducesResponseType(typeof(OpenBankingPaymentResponse), 200)]
    public async Task<IActionResult> GetPaymentStatus(string paymentId)
    {
        _logger.LogInformation("OpenBanking: Get payment status {PaymentId}", paymentId);

        var response = new OpenBankingPaymentResponse
        {
            DomesticPaymentId = paymentId,
            Status = "AcceptedSettlementCompleted",
            StatusUpdateDateTime = DateTime.UtcNow
        };

        return Ok(new { Data = response });
    }

    /// <summary>
    /// </summary>
    [HttpPost("funds-confirmations")]
    [ProducesResponseType(typeof(OpenBankingFundsConfirmation), 200)]
    public async Task<IActionResult> GetFundsConfirmation(
        [FromBody] OpenBankingFundsConfirmationRequest request)
    {
        _logger.LogInformation("OpenBanking: Funds confirmation check");

        var response = new OpenBankingFundsConfirmation
        {
            FundsConfirmationId = Guid.NewGuid().ToString(),
            ConsentId = request.Data.ConsentId,
            FundsAvailable = true,
            Reference = request.Data.Reference
        };

        return Ok(new { Data = response });
    }
}

#region OpenBanking Models

public class OpenBankingAccount
{
    public string AccountId { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public string AccountType { get; set; } = string.Empty;
    public string AccountSubType { get; set; } = string.Empty;
    public string Nickname { get; set; } = string.Empty;
    public List<AccountIdentification> Account { get; set; } = new();
}

public class AccountIdentification
{
    public string SchemeName { get; set; } = string.Empty;
    public string Identification { get; set; } = string.Empty;
}

public class OpenBankingBalance
{
    public string AccountId { get; set; } = string.Empty;
    public string CreditDebitIndicator { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public DateTime DateTime { get; set; }
    public Amount Amount { get; set; } = new();
}

public class OpenBankingTransaction
{
    public string AccountId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string CreditDebitIndicator { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime BookingDateTime { get; set; }
    public DateTime ValueDateTime { get; set; }
    public Amount Amount { get; set; } = new();
    public string TransactionInformation { get; set; } = string.Empty;
    public BankTransactionCode BankTransactionCode { get; set; } = new();
}

public class BankTransactionCode
{
    public string Code { get; set; } = string.Empty;
    public string SubCode { get; set; } = string.Empty;
}

public class Amount
{
    public string Amount { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
}

public class OpenBankingPaymentRequest
{
    public PaymentData Data { get; set; } = new();
}

public class PaymentData
{
    public string ConsentId { get; set; } = string.Empty;
    public PaymentInitiation Initiation { get; set; } = new();
}

public class PaymentInitiation
{
    public string InstructionIdentification { get; set; } = string.Empty;
    public string EndToEndIdentification { get; set; } = string.Empty;
    public Amount InstructedAmount { get; set; } = new();
    public CreditorAccount CreditorAccount { get; set; } = new();
    public string RemittanceInformation { get; set; } = string.Empty;
}

public class CreditorAccount
{
    public string SchemeName { get; set; } = string.Empty;
    public string Identification { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
}

public class OpenBankingPaymentResponse
{
    public string DomesticPaymentId { get; set; } = string.Empty;
    public string? ConsentId { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime CreationDateTime { get; set; }
    public DateTime StatusUpdateDateTime { get; set; }
    public PaymentInitiation? Initiation { get; set; }
}

public class OpenBankingFundsConfirmationRequest
{
    public FundsConfirmationData Data { get; set; } = new();
}

public class FundsConfirmationData
{
    public string ConsentId { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public Amount InstructedAmount { get; set; } = new();
}

public class OpenBankingFundsConfirmation
{
    public string FundsConfirmationId { get; set; } = string.Empty;
    public string ConsentId { get; set; } = string.Empty;
    public bool FundsAvailable { get; set; }
    public string Reference { get; set; } = string.Empty;
}

#endregion
