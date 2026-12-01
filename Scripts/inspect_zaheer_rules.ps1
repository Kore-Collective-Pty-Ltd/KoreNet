# Inspect Zaheer's inbox rules + mailbox forwarding via Exchange Online app-only.
$ErrorActionPreference = "Stop"
$appId = python -c @"
import sys; sys.path.insert(0, r'C:\Code\KoreNetFinal\KoreNet\Scripts')
import dispatch_treasury_signoff_batch2 as b2
store = b2.kck.cluster_secrets()
print(store.get('MicrosoftGraph__ClientId') or store.get('AZURE_AD_CLIENT_ID'))
"@
$secret = python -c @"
import sys; sys.path.insert(0, r'C:\Code\KoreNetFinal\KoreNet\Scripts')
import dispatch_treasury_signoff_batch2 as b2
store = b2.kck.cluster_secrets()
print(store.get('MicrosoftGraph__ClientSecret') or store.get('AZURE_AD_CLIENT_SECRET'))
"@
Import-Module ExchangeOnlineManagement
$cred = New-Object System.Management.Automation.PSCredential($appId, (ConvertTo-SecureString $secret -AsPlainText -Force))
Connect-ExchangeOnline -AppId $appId -ClientSecretCredential $cred -Organization korenet.cloud -ShowBanner:$false
Write-Host "=== Inbox rules ==="
Get-InboxRule -Mailbox zaheer@korenet.cloud | Select-Object Name,Enabled,ForwardTo,ForwardAsAttachmentTo,RedirectTo | Format-List
Write-Host "=== Mailbox forwarding ==="
Get-Mailbox zaheer@korenet.cloud | Select-Object ForwardingAddress,ForwardingSmtpAddress,DeliverToMailboxAndForward | Format-List
