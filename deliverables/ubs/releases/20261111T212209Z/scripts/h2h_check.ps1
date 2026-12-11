# UBS H2H reachability probe — parameters only, nothing is uploaded.
param([string]$SftpHost = "sftp-test.ubs.com",
      [int]$SftpPort = 22,
      [string]$ApiBase = "https://api-test.ubs.com")
Write-Output "== UBS H2H reachability (bank-supplied endpoints) =="
$r = Test-NetConnection -ComputerName $SftpHost -Port $SftpPort -WarningAction SilentlyContinue
Write-Output ("-- TCP {0}:{1} -> {2}" -f $SftpHost, $SftpPort, $(if ($r.TcpTestSucceeded) {"reachable"} else {"UNREACHABLE"}))
& curl.exe -sS -o NUL -w "-- API http_code=%{http_code} remote=%{remote_ip}:%{remote_port}`n" --max-time 15 $ApiBase
Write-Output "Submit results at https://ubs.korenet.cloud/onboarding/h2h-credentials"
