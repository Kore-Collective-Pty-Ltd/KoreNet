Write-Host "Running restore, build and tests (requires .NET SDK pinned in global.json)"

$sln = "KoreNet.Solution.sln"
if (-not (Test-Path $sln)) {
	Write-Error "Solution file '$sln' not found in repository root. Update this script to point to the correct solution file."
	exit 2
}

dotnet restore $sln
if ($LASTEXITCODE -ne 0) { throw "dotnet restore failed" }

dotnet build $sln --no-restore
if ($LASTEXITCODE -ne 0) { throw "dotnet build failed" }

dotnet test $sln --no-build
if ($LASTEXITCODE -ne 0) { throw "dotnet test failed" }

Write-Host "Restore, build and tests completed successfully"
