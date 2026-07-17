#!/bin/bash

# KoreNet .NET 9 Upgrade Script (Linux/macOS)
# This script upgrades all projects to .NET 9 and updates all package references to latest versions

echo "🚀 Starting KoreNet .NET 9 Upgrade Process..."

# Find all .csproj files (excluding obj and bin directories)
PROJECT_FILES=$(find . -name "*.csproj" -not -path "*/obj/*" -not -path "*/bin/*")
PROJECT_COUNT=$(echo "$PROJECT_FILES" | wc -l)

echo "📁 Found $PROJECT_COUNT project files to upgrade:"
echo "$PROJECT_FILES" | sed 's/^/   - /'

# Process each project file
while IFS= read -r project_file; do
    echo ""
    echo "🔧 Processing: $project_file"
    
    # Create backup
    backup_file="${project_file}.backup"
    cp "$project_file" "$backup_file"
    echo "   ✅ Backup created: $backup_file"
    
    # Update target framework to .NET 9
    sed -i 's/<TargetFramework>net[0-9]\+\.[0-9]\+<\/TargetFramework>/<TargetFramework>net9.0<\/TargetFramework>/g' "$project_file"
    sed -i 's/<TargetFrameworks>.*<\/TargetFrameworks>/<TargetFramework>net9.0<\/TargetFramework>/g' "$project_file"
    
    # Update package references to latest versions for .NET 9
    # Microsoft packages
    sed -i 's/\(Microsoft\.AspNetCore\.[^"]*" Version="\)[^"]*/\19.*/g' "$project_file"
    sed -i 's/\(Microsoft\.Extensions\.[^"]*" Version="\)[^"]*/\19.*/g' "$project_file"
    sed -i 's/\(Microsoft\.EntityFrameworkCore\.[^"]*" Version="\)[^"]*/\19.*/g' "$project_file"
    sed -i 's/\(Microsoft\.NET\.Test\.Sdk" Version="\)[^"]*/\117.*/g' "$project_file"
    
    # gRPC packages
    sed -i 's/\(Grpc\.Net\.Client" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(Grpc\.Tools" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(Google\.Protobuf" Version="\)[^"]*/\13.*/g' "$project_file"
    
    # Other common packages
    sed -i 's/\(Swashbuckle\.AspNetCore" Version="\)[^"]*/\17.*/g' "$project_file"
    sed -i 's/\(Serilog\.AspNetCore" Version="\)[^"]*/\18.*/g' "$project_file"
    sed -i 's/\(Microsoft\.ApplicationInsights\.AspNetCore" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(AspNetCore\.HealthChecks\.[^"]*" Version="\)[^"]*/\18.*/g' "$project_file"
    sed -i 's/\(QuestPDF" Version="\)[^"]*/\12024.*/g' "$project_file"
    sed -i 's/\(Azure\.Storage\.Blobs" Version="\)[^"]*/\112.*/g' "$project_file"
    sed -i 's/\(xunit" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(xunit\.runner\.visualstudio" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(Nethereum\.Web3" Version="\)[^"]*/\14.29.0/g' "$project_file"
    sed -i 's/\(Stripe\.net" Version="\)[^"]*/\145.*/g' "$project_file"
    sed -i 's/\(System\.Text\.Json" Version="\)[^"]*/\19.*/g' "$project_file"
    sed -i 's/\(Newtonsoft\.Json" Version="\)[^"]*/\113.*/g' "$project_file"
    sed -i 's/\(AutoMapper" Version="\)[^"]*/\113.*/g' "$project_file"
    sed -i 's/\(FluentValidation" Version="\)[^"]*/\111.*/g' "$project_file"
    sed -i 's/\(MediatR" Version="\)[^"]*/\112.*/g' "$project_file"
    sed -i 's/\(Polly" Version="\)[^"]*/\18.*/g' "$project_file"
    sed -i 's/\(StackExchange\.Redis" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(RabbitMQ\.Client" Version="\)[^"]*/\16.*/g' "$project_file"
    sed -i 's/\(Dapper" Version="\)[^"]*/\12.*/g' "$project_file"
    sed -i 's/\(NLog" Version="\)[^"]*/\15.*/g' "$project_file"
    sed -i 's/\(Moq" Version="\)[^"]*/\14.*/g' "$project_file"
    sed -i 's/\(FluentAssertions" Version="\)[^"]*/\16.*/g' "$project_file"
    sed -i 's/\(Bogus" Version="\)[^"]*/\135.*/g' "$project_file"
    sed -i 's/\(BenchmarkDotNet" Version="\)[^"]*/\10.*/g' "$project_file"
    
    echo "   ✅ Updated target framework and package versions"
done <<< "$PROJECT_FILES"

echo ""
echo "🔄 Restoring packages for all projects..."
if dotnet restore KoreNet.Solution.sln --verbosity minimal; then
    echo "✅ Package restore completed successfully"
else
    echo "❌ Package restore failed"
    echo "   You may need to run 'dotnet restore' manually for individual projects"
fi

echo ""
echo "🏗️ Building solution to verify upgrade..."
if dotnet build KoreNet.Solution.sln --configuration Release --verbosity minimal; then
    echo "✅ Build completed successfully"
else
    echo "❌ Build failed"
    echo "   Please review build errors and fix any compatibility issues"
fi

echo ""
echo "📊 Upgrade Summary:"
echo "   • Projects upgraded: $PROJECT_COUNT"
echo "   • Target framework: .NET 9.0"
echo "   • Package versions: Updated to latest compatible"
echo "   • Backup files: Created with .backup extension"

echo ""
echo "🎉 .NET 9 upgrade process completed!"
echo "   Next steps:"
echo "   1. Review any build warnings or errors"
echo "   2. Test your applications thoroughly"
echo "   3. Update CI/CD pipelines to use .NET 9"
echo "   4. Remove .backup files once satisfied with upgrade"
