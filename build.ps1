Write-Host "=== KoreNet Build Script ===" -ForegroundColor Cyan
Write-Host "Checking .NET SDK version..." -ForegroundColor Yellow
dotnet --info

Write-Host ""
Write-Host "Restoring dependencies..." -ForegroundColor Yellow
dotnet restore

Write-Host ""
Write-Host "Building solution..." -ForegroundColor Yellow
dotnet build -c Release

Write-Host ""
Write-Host "Running tests..." -ForegroundColor Yellow
dotnet test --no-build --verbosity normal

Write-Host ""
Write-Host "Build completed successfully!" -ForegroundColor Green
