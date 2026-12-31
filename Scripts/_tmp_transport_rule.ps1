$ErrorActionPreference = "Stop"
$tok = az account get-access-token --resource https://outlook.office365.com --query accessToken -o tsv
Import-Module ExchangeOnlineManagement
Connect-ExchangeOnline -AccessToken $tok -UserPrincipalName bryan@korenet.cloud -ShowBanner:$false
# check existing rule first
$existing = Get-TransportRule -Identity "SettlementAliases-to-AcbOps" -ErrorAction SilentlyContinue
if ($existing) { Write-Host "RULE_EXISTS"; $existing | Format-List Name,State,BlindCopyTo,RecipientAddressContainsWords }
else {
  New-TransportRule -Name "SettlementAliases-to-AcbOps" -Priority 0 -Mode Enforce `
    -RecipientAddressContainsWords "settlement@korenet.cloud","integration@korenet.cloud" `
    -BlindCopyTo "acbops@korenet.cloud" `
    -Comments "BCC settlement/integration alias mail to acbops for ingestion"
  Write-Host "RULE_CREATED"
}
Get-TransportRule -Identity "SettlementAliases-to-AcbOps" | Format-List Name,State,BlindCopyTo,RecipientAddressContainsWords,Mode
Disconnect-ExchangeOnline -Confirm:$false
