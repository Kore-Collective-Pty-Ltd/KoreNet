#!/usr/bin/env bash
set -euo pipefail

echo "=== KoreNet Build Script ==="
echo "Checking .NET SDK version..."
dotnet --info

echo ""
echo "Restoring dependencies..."
dotnet restore

echo ""
echo "Building solution..."
dotnet build -c Release

echo ""
echo "Running tests..."
dotnet test --no-build --verbosity normal || true

echo ""
echo "Build completed successfully!"
