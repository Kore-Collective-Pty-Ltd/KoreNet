using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class PaymentController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;

        public PaymentController(IVaultHandler vaultHandler)
        {
            _vaultHandler = vaultHandler;
        }

        [HttpGet("cards")]
        public async Task<IActionResult> GetAllCards()
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                var cards = new List<CardSummary>();
                
                foreach (var vault in vaults)
                {
                    foreach (var cardDescription in vault.IssuedCards)
                    {
                        cards.Add(new CardSummary
                        {
                            CardId = Guid.NewGuid().ToString(),
                            CardDescription = cardDescription,
                            VaultId = vault.VaultId,
                            VaultName = vault.VaultName,
                            Status = "Active",
                            Balance = vault.Balance
                        });
                    }
                }
                
                return Ok(cards);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("cards/{cardId}/test")]
        public async Task<IActionResult> TestCard(string cardId, [FromBody] CardTestRequest request)
        {
            try
            {
                var result = new
                {
                    cardId,
                    amount = request.Amount,
                    merchant = request.Merchant,
                    authorized = request.Amount <= 10000,
                    authCode = Guid.NewGuid().ToString("N")[..6].ToUpper(),
                    timestamp = DateTime.UtcNow
                };
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("cards/{cardId}/status")]
        public async Task<IActionResult> UpdateCardStatus(string cardId, [FromBody] CardStatusRequest request)
        {
            try
            {
                var result = new
                {
                    cardId,
                    previousStatus = "Active",
                    newStatus = request.Status,
                    updatedAt = DateTime.UtcNow
                };
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("page")]
        [AllowAnonymous]
        public async Task<IActionResult> PaymentPage()
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            var cards = new List<CardSummary>();
            
            foreach (var vault in vaults)
            {
                foreach (var cardDescription in vault.IssuedCards)
                {
                    cards.Add(new CardSummary
                    {
                        CardId = Guid.NewGuid().ToString(),
                        CardDescription = cardDescription,
                        VaultId = vault.VaultId,
                        VaultName = vault.VaultName,
                        Status = "Active",
                        Balance = vault.Balance
                    });
                }
            }

            var html = $@"
<!DOCTYPE html>
<html>
<head>
    <title>Payment Management</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .payment-section {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }}
        .card-dropdown {{ width: 100%; padding: 10px; margin: 10px 0; }}
        .card-details {{ margin: 15px 0; padding: 10px; background: #f5f5f5; border-radius: 3px; }}
        .action-buttons {{ margin: 10px 0; }}
        .btn {{ padding: 8px 15px; margin: 5px; border: none; border-radius: 3px; cursor: pointer; }}
        .btn-primary {{ background: #007bff; color: white; }}
        .btn-warning {{ background: #ffc107; color: black; }}
        .btn-danger {{ background: #dc3545; color: white; }}
        .test-section {{ margin: 15px 0; }}
        .input-field {{ width: 200px; padding: 5px; margin: 5px; }}
    </style>
    <script>
        function updateCardDetails() {{
            const dropdown = document.getElementById('cardDropdown');
            const selectedCard = dropdown.value;
            const detailsDiv = document.getElementById('cardDetails');
            
            if (selectedCard) {{
                const cardData = JSON.parse(selectedCard);
                detailsDiv.innerHTML = `
                    <h4>${{cardData.cardDescription}}</h4>
                    <p><strong>Vault:</strong> ${{cardData.vaultName}}</p>
                    <p><strong>Balance:</strong> ${{cardData.balance.toLocaleString()}} EUR</p>
                    <p><strong>Status:</strong> ${{cardData.status}}</p>
                `;
                detailsDiv.style.display = 'block';
            }} else {{
                detailsDiv.style.display = 'none';
            }}
        }}
        
        function testCard() {{
            const dropdown = document.getElementById('cardDropdown');
            const amount = document.getElementById('testAmount').value;
            const merchant = document.getElementById('testMerchant').value;
            
            if (!dropdown.value || !amount) {{
                alert('Please select a card and enter an amount');
                return;
            }}
            
            const cardData = JSON.parse(dropdown.value);
            alert(`Testing ${{cardData.cardDescription}} for ${{amount}} EUR at ${{merchant || 'Test Merchant'}}`);
        }}
        
        function updateCardStatus(status) {{
            const dropdown = document.getElementById('cardDropdown');
            if (!dropdown.value) {{
                alert('Please select a card first');
                return;
            }}
            
            const cardData = JSON.parse(dropdown.value);
            alert(`${{cardData.cardDescription}} status updated to: ${{status}}`);
        }}
    </script>
</head>
<body>
    <h1>Payment Management Dashboard</h1>
    
    <div class='payment-section'>
        <h2>Card Selection</h2>
        <select id='cardDropdown' class='card-dropdown' onchange='updateCardDetails()'>
            <option value=''>Select a card...</option>
            {string.Join("", cards.Select(c => $@"
            <option value='{System.Text.Json.JsonSerializer.Serialize(c).Replace("'", "&apos;")}'>{c.CardDescription} - {c.VaultName}</option>
            "))}
        </select>
        
        <div id='cardDetails' class='card-details' style='display: none;'>
        </div>
    </div>
    
    <div class='payment-section'>
        <h2>Card Management</h2>
        <div class='action-buttons'>
            <button class='btn btn-primary' onclick='updateCardStatus(""Active"")'>Activate Card</button>
            <button class='btn btn-warning' onclick='updateCardStatus(""Suspended"")'>Suspend Card</button>
            <button class='btn btn-danger' onclick='updateCardStatus(""Blocked"")'>Block Card</button>
        </div>
    </div>
    
    <div class='payment-section'>
        <h2>Card Testing</h2>
        <div class='test-section'>
            <input type='number' id='testAmount' class='input-field' placeholder='Amount (EUR)' />
            <input type='text' id='testMerchant' class='input-field' placeholder='Merchant (optional)' />
            <button class='btn btn-primary' onclick='testCard()'>Test Authorization</button>
        </div>
    </div>
</body>
</html>";
            
            return Content(html, "text/html");
        }
    }

    public class CardSummary
    {
        public string CardId { get; set; } = string.Empty;
        public string CardDescription { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string Status { get; set; } = "Active";
        public double Balance { get; set; }
    }

    public class CardTestRequest
    {
        public double Amount { get; set; }
        public string Merchant { get; set; } = string.Empty;
    }

    public class CardStatusRequest
    {
        public string Status { get; set; } = string.Empty;
    }
}
