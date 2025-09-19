Write-Host "Running restore, build and tests (requires .NET SDK pinned in global.json)"

dotnet restore
if ($LASTEXITCODE -ne 0) { throw "dotnet restore failed" }

dotnet build --no-restore
if ($LASTEXITCODE -ne 0) { throw "dotnet build failed" }

dotnet test --no-build
if ($LASTEXITCODE -ne 0) { throw "dotnet test failed" }

Write-Host "Restore, build and tests completed successfully"
