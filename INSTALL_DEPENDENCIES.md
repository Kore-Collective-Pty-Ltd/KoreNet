# KoreNet Dependencies Installation Guide

This guide will help you install all required dependencies for running KoreNet tests on Windows.

## Prerequisites

Ensure you have Python 3.10 or higher installed:
```powershell
python --version
```

## Installation Steps

### Step 1: Navigate to KoreNet Directory

```powershell
cd "C:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet"
```

### Step 2: Update Repository (Fix Merge Conflicts)

```powershell
# Stash any uncommitted changes
git stash

# Pull latest changes
git pull origin main

# Restore your changes if needed
git stash pop
```

### Step 3: Install Dependencies

**Option A: Using pip (Recommended)**
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Option B: Using specific Python version**
```powershell
C:\Users\bryan\AppData\Local\Programs\Python\Python313\python.exe -m pip install --upgrade pip
C:\Users\bryan\AppData\Local\Programs\Python\Python313\python.exe -m pip install -r requirements.txt
```

### Step 4: Verify Installation

Check that key packages are installed:
```powershell
python -c "import jwt; print('PyJWT:', jwt.__version__)"
python -c "import azure.identity; print('Azure Identity: OK')"
python -c "import grpc; print('gRPC: OK')"
python -c "import pytest; print('pytest: OK')"
```

## Common Issues and Solutions

### Issue 1: ModuleNotFoundError for 'jwt'
```powershell
python -m pip install PyJWT==2.8.0
```

### Issue 2: ModuleNotFoundError for 'azure'
```powershell
python -m pip install azure-identity==1.15.0 azure-keyvault-secrets==4.7.0
```

### Issue 3: ModuleNotFoundError for 'grpc'
```powershell
python -m pip install grpcio>=1.59.0 grpcio-tools>=1.59.0
```

### Issue 4: Permission Errors
Run PowerShell as Administrator or use `--user` flag:
```powershell
python -m pip install --user -r requirements.txt
```

### Issue 5: SSL Certificate Errors
```powershell
python -m pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
```

## Running Tests

After installing dependencies, run tests with:

```powershell
# Run all tests
python -m pytest -v

# Run specific test file
python -m pytest test_binance_bitcoin_transfer.py -v

# Run tests quietly
python -m pytest -q

# Run with detailed output
python -m pytest -vv --tb=long
```

## Installing in Virtual Environment (Optional but Recommended)

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest -v

# Deactivate when done
deactivate
```

## Package Versions

All required packages are listed in `requirements.txt`:

- **Core Testing**: pytest, pytest-asyncio
- **JWT Authentication**: PyJWT 2.8.0, cryptography
- **Azure SDK**: azure-identity, azure-keyvault-secrets, azure-storage-blob
- **gRPC**: grpcio, grpcio-tools, protobuf
- **HTTP**: requests, urllib3, aiohttp
- **Data Processing**: pandas, reportlab, openpyxl, python-docx
- **Utilities**: python-dotenv, pyyaml, typing-extensions

## Support

If you encounter any issues not covered here, please check:
1. Python version (must be 3.10+)
2. Internet connectivity for package downloads
3. Antivirus/firewall settings that might block pip
4. Available disk space for package installation

For persistent issues, consider using a fresh virtual environment.
