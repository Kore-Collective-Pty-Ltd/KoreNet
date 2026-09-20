# PowerShell script to run TruffleHog secret scan
npx trufflehog filesystem . > secret_leak_report.txt