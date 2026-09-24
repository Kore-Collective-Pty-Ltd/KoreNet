# Build welcome packs for Gustavo, JPMorgan, Fidelity
# Creates K0re-protected PFXs and zips per-client welcome packs
$ErrorActionPreference = 'Stop'

function Create-Pfx {
    param($subject, $dns, $outPath)
    $pwd = ConvertTo-SecureString 'K0re' -AsPlainText -Force
    $cert = New-SelfSignedCertificate -Subject $subject -DnsName $dns -KeyExportPolicy Exportable -KeySpec Signature -CertStoreLocation 'Cert:\CurrentUser\My' -KeyLength 2048 -NotAfter (Get-Date).AddYears(2)
    Export-PfxCertificate -Cert $cert -FilePath $outPath -Password $pwd -Force
    Remove-Item -Path "Cert:\CurrentUser\My\$($cert.Thumbprint)" -Force -ErrorAction SilentlyContinue
    Write-Host "Created PFX: $outPath"
}

# Ensure working dir is repo root
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location ..\

# Create PFXs for Gustavo and JPMorgan
Create-Pfx -subject 'CN=gustavo@korenet.vip' -dns 'gustavo.korenet.vip' -outPath (Join-Path (Get-Location) 'gustavo-client-cert-K0re.pfx')
Create-Pfx -subject 'CN=jpmorgan@korenet.vip' -dns 'jpmorgan.korenet.vip' -outPath (Join-Path (Get-Location) 'jpmorgan-client-cert-K0re.pfx')

# Prepare API keys
$gustavoKey = 'kn_prod_389071204_508486552_gustavo'
$fidelityKey = 'kn_prod_695556607_721782332_fidelity'
$jpmKey = 'kn_prod_' + ([System.Guid]::NewGuid().ToString('N').Substring(0,12)) + '_jpmorgan'

# Create per-client folders and content
$clients = @(
    @{ id='gustavo'; apiKey=$gustavoKey; pfx='gustavo-client-cert-K0re.pfx' },
    @{ id='jpmorgan'; apiKey=$jpmKey; pfx='jpmorgan-client-cert-K0re.pfx' },
    @{ id='fidelity'; apiKey=$fidelityKey; pfx='fidelity-client-cert-K0re.pfx' }
)

foreach ($c in $clients) {
    $dir = Join-Path (Get-Location) "welcome_$($c.id)"
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    New-Item -Path $dir -ItemType Directory | Out-Null

    # API key file
    Set-Content -Path (Join-Path $dir 'api_key.txt') -Value $c.apiKey -NoNewline

    # README with PFX password
    $readme = @"
Welcome pack for $($c.id)

Files included:
- api_key.txt  (production API key)
- client-cert-K0re.pfx  (PFX certificate; password: K0re)
- rails_setup.md  (Rails setup instructions)
- .env.sample  (sample environment file)

PFX password: K0re
"@
    Set-Content -Path (Join-Path $dir 'README.txt') -Value $readme

    # Rails setup instructions
     $rails = @"
Rails setup (minimal)

1. Install Ruby and Rails (example using rbenv):
    - rbenv install 3.1.0
    - rbenv global 3.1.0
    - gem install bundler
    - bundle install

2. Set environment variables (example .env):
    - See .env.sample included

3. Run DB migrations (if any):
    - bundle exec rails db:create
    - bundle exec rails db:migrate

4. Start the server (development):
    - bundle exec rails server -p 3000

Notes:
- Store API keys and PFXs securely in production (Key Vault / Secrets Manager).
- PFX is password protected with 'K0re'.
"@
    Set-Content -Path (Join-Path $dir 'rails_setup.md') -Value $rails

    # .env sample
    $envSample = @"
# Sample .env
RAILS_ENV=production
KORENET_API_KEY=$($c.apiKey)
KORENET_API_URL=https://korenet-api.bank.korenet.cloud
PFX_FILE=client-cert-K0re.pfx
PFX_PASSWORD=K0re
"@
    Set-Content -Path (Join-Path $dir '.env.sample') -Value $envSample

    # Copy or move the relevant PFX into the folder
    $srcPfx = Join-Path (Get-Location) $c.pfx
    if (-not (Test-Path $srcPfx)) {
        Write-Host "Warning: PFX not found: $srcPfx"
    } else {
        Copy-Item -Path $srcPfx -Destination (Join-Path $dir 'client-cert-K0re.pfx') -Force
    }

    # Create ZIP
    $zipName = Join-Path (Get-Location) "welcome_$($c.id).zip"
    if (Test-Path $zipName) { Remove-Item $zipName -Force }
    Compress-Archive -Path $dir -DestinationPath $zipName -Force
    Write-Host "Created package: $zipName"
}

Write-Host "All welcome packs created."
