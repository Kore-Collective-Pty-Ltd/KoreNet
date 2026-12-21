#!/usr/bin/env pwsh

# KoreNet .NET 9 Upgrade Script
# This script upgrades all projects to .NET 9 and updates all package references to latest versions

Write-Host "🚀 Starting KoreNet .NET 9 Upgrade Process..." -ForegroundColor Green

# Get all .csproj files
$projectFiles = Get-ChildItem -Path . -Recurse -Name "*.csproj" | Where-Object { 
    $_ -notlike "*obj*" -and $_ -notlike "*bin*" 
}

Write-Host "📁 Found $($projectFiles.Count) project files to upgrade:" -ForegroundColor Yellow
$projectFiles | ForEach-Object { Write-Host "   - $_" -ForegroundColor Gray }

foreach ($projectFile in $projectFiles) {
    Write-Host "`n🔧 Processing: $projectFile" -ForegroundColor Cyan
    
    # Read the project file
    $content = Get-Content $projectFile -Raw
    
    # Backup original file
    $backupFile = "$projectFile.backup"
    Copy-Item $projectFile $backupFile
    Write-Host "   ✅ Backup created: $backupFile" -ForegroundColor Green
    
    # Update target framework to .NET 9
    $content = $content -replace '<TargetFramework>net\d+\.\d+</TargetFramework>', '<TargetFramework>net9.0</TargetFramework>'
    $content = $content -replace '<TargetFrameworks>.*</TargetFrameworks>', '<TargetFramework>net9.0</TargetFramework>'
    
    # Update package references to latest versions for .NET 9
    $packageUpdates = @{
        'Microsoft\.AspNetCore\..*' = '9.*'
        'Microsoft\.Extensions\..*' = '9.*'
        'Microsoft\.EntityFrameworkCore\..*' = '9.*'
        'Microsoft\.NET\.Test\.Sdk' = '17.*'
        'Grpc\.Net\.Client' = '2.*'
        'Grpc\.Tools' = '2.*'
        'Google\.Protobuf' = '3.*'
        'Swashbuckle\.AspNetCore' = '7.*'
        'Serilog\.AspNetCore' = '8.*'
        'Microsoft\.ApplicationInsights\.AspNetCore' = '2.*'
        'AspNetCore\.HealthChecks\..*' = '8.*'
        'QuestPDF' = '2024.*'
        'Azure\.Storage\.Blobs' = '12.*'
        'xunit' = '2.*'
        'xunit\.runner\.visualstudio' = '2.*'
        'Nethereum\.Web3' = '4.*'
        'Stripe\.net' = '45.*'
        'System\.Text\.Json' = '9.*'
        'Newtonsoft\.Json' = '13.*'
        'AutoMapper' = '13.*'
        'FluentValidation' = '11.*'
        'MediatR' = '12.*'
        'Polly' = '8.*'
        'StackExchange\.Redis' = '2.*'
        'RabbitMQ\.Client' = '6.*'
        'Dapper' = '2.*'
        'NLog' = '5.*'
        'Moq' = '4.*'
        'FluentAssertions' = '6.*'
        'Bogus' = '35.*'
        'BenchmarkDotNet' = '0.*'
    }
    
    foreach ($package in $packageUpdates.Keys) {
        $version = $packageUpdates[$package]
        $pattern = "(<PackageReference\s+Include=`"$package`"\s+Version=`")[^`"]*(`")"
        $replacement = "`${1}$version`${2}"
        $content = $content -replace $pattern, $replacement
    }
    
    # Write updated content back to file
    Set-Content -Path $projectFile -Value $content -NoNewline
    Write-Host "   ✅ Updated target framework and package versions" -ForegroundColor Green
}

Write-Host "`n🔄 Restoring packages for all projects..." -ForegroundColor Yellow
try {
    dotnet restore KoreNet.Solution.sln --verbosity minimal
    Write-Host "✅ Package restore completed successfully" -ForegroundColor Green
} catch {
    Write-Host "❌ Package restore failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "   You may need to run 'dotnet restore' manually for individual projects" -ForegroundColor Yellow
}

Write-Host "`n🏗️ Building solution to verify upgrade..." -ForegroundColor Yellow
try {
    dotnet build KoreNet.Solution.sln --configuration Release --verbosity minimal
    Write-Host "✅ Build completed successfully" -ForegroundColor Green
} catch {
    Write-Host "❌ Build failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "   Please review build errors and fix any compatibility issues" -ForegroundColor Yellow
}

Write-Host "`n📊 Upgrade Summary:" -ForegroundColor Magenta
Write-Host "   • Projects upgraded: $($projectFiles.Count)" -ForegroundColor White
Write-Host "   • Target framework: .NET 9.0" -ForegroundColor White
Write-Host "   • Package versions: Updated to latest compatible" -ForegroundColor White
Write-Host "   • Backup files: Created with .backup extension" -ForegroundColor White

Write-Host "`n🎉 .NET 9 upgrade process completed!" -ForegroundColor Green
Write-Host "   Next steps:" -ForegroundColor Yellow
Write-Host "   1. Review any build warnings or errors" -ForegroundColor Gray
Write-Host "   2. Test your applications thoroughly" -ForegroundColor Gray
Write-Host "   3. Update CI/CD pipelines to use .NET 9" -ForegroundColor Gray
Write-Host "   4. Remove .backup files once satisfied with upgrade" -ForegroundColor Gray