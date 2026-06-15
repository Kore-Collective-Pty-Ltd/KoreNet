# PowerShell Scheduled Task for 12-Hourly Quarantine Scan
# This script creates a scheduled task to run automate_quarantine.py every 12 hours

$Action = New-ScheduledTaskAction -Execute 'C:/Users/bryan/AppData/Local/Programs/Python/Python313/python.exe' -Argument 'C:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\automate_quarantine.py'
$Trigger = New-ScheduledTaskTrigger -Daily -At 00:00AM
$Trigger2 = New-ScheduledTaskTrigger -Daily -At 12:00PM
$Principal = New-ScheduledTaskPrincipal -UserId "$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName 'KoreNetQuarantineScan' -Action $Action -Trigger $Trigger,$Trigger2 -Principal $Principal -Description 'Scan and quarantine breach files every 12 hours.'
