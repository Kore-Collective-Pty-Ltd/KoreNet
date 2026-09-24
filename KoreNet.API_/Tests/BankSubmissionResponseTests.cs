using System.Collections.Generic;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Guards the one rule that makes a bank submission trustworthy: a reference must come from
/// the bank. These handlers previously synthesised "REF-{timestamp}" when the response carried
/// no reference field, reported Success, and published transaction.bank.submitted to the bus —
/// a payment acknowledgment carrying an identifier no bank ever issued. Reinstating any default
/// value in the reference lookup brings that back silently, so these tests exist to fail loudly.
/// </summary>
public class BankSubmissionResponseTests
{
    private static Dictionary<string, object> Body(params (string Key, object Value)[] pairs)
    {
        var values = new Dictionary<string, object>();
        foreach (var (key, value) in pairs)
        {
            values[key] = value;
        }

        return values;
    }

    [Fact]
    public void Reference_present_is_accepted_verbatim()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "FNB", Body(("fnb_reference", "FNB-9912"), ("transaction_number", "TX-77")),
            "fnb_reference", "transaction_number");

        Assert.True(result.Success);
        Assert.Equal("FNB-9912", result.Reference);
        Assert.Equal("TX-77", result.TransactionId);
    }

    [Fact]
    public void Missing_reference_key_is_not_a_successful_submission()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "Capitec", Body(("transaction_id", "TX-1")), "capitec_ref", "transaction_id");

        Assert.False(result.Success);
        Assert.Contains("refusing to fabricate", result.ErrorMessage);
        Assert.Equal(string.Empty, result.Reference);
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void Blank_reference_is_not_a_successful_submission(string blank)
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "ABSA", Body(("paymentReference", blank)), "paymentReference", "absaTransactionId");

        Assert.False(result.Success);
        Assert.Equal(string.Empty, result.Reference);
    }

    [Fact]
    public void Null_body_is_not_a_successful_submission()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "Standard Bank", null, "payment_id", "transaction_id");

        Assert.False(result.Success);
        Assert.Contains("refusing to fabricate", result.ErrorMessage);
    }

    [Fact]
    public void Failure_never_yields_a_synthesised_reference()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "Citibank", Body(("unrelated", "x")), "reference_id", "bank_transaction_id");

        Assert.False(result.Success);
        Assert.DoesNotContain("REF-", result.Reference);
        Assert.Equal(string.Empty, result.Reference);
    }

    [Fact]
    public void Missing_transaction_id_does_not_block_a_referenced_submission()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "Deutsche Bank", Body(("paymentId", "DB-1")), "paymentId", "bankTransactionId");

        Assert.True(result.Success);
        Assert.Equal("DB-1", result.Reference);
        Assert.Equal(string.Empty, result.TransactionId);
    }

    [Fact]
    public void Bank_name_is_carried_into_the_refusal_for_triage()
    {
        var result = TransactionProcessorService.InterpretBankResponse(
            "Standard Bank", Body(), "payment_id", "transaction_id");

        Assert.False(result.Success);
        Assert.StartsWith("Standard Bank", result.ErrorMessage);
    }
}
