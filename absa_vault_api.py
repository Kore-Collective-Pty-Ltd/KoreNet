#!/usr/bin/env python3
"""
FastAPI service for ABSA Sovereign Perpetual Vault Generation
Provides REST API endpoints for on-demand vault documentation generation
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, List
import os
import json
from datetime import datetime
import uvicorn

from create_absa_sovereign_perpetual_vault_kore_collective import (
    ABSASovereignVaultGenerator,
)

app = FastAPI(
    title="ABSA Sovereign Vault Generator API",
    description="REST API for generating ABSA Sovereign Perpetual Vault documentation",
    version="4.5.2",
)

OUTPUT_DIR = "/app/output"
os.makedirs(OUTPUT_DIR, exist_ok=True)


class VaultGenerationRequest(BaseModel):
    """Request model for vault generation"""

    vault_owner: Optional[str] = "Kore Collective Pty Ltd"
    custodian_1: Optional[str] = "Bryan Wayne Maiden"
    custodian_2: Optional[str] = "Francis Hendrika van Heerden"
    generate_all: bool = True


class VaultGenerationResponse(BaseModel):
    """Response model for vault generation"""

    status: str
    vault_id: str
    kore_id: str
    new_account: str
    local_bank_id: str
    timestamp: str
    files: List[str]
    message: str


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "ABSA Sovereign Vault Generator API",
        "version": "4.5.2",
        "status": "operational",
        "endpoints": {
            "health": "/health",
            "generate": "/api/v1/vault/generate",
            "list": "/api/v1/vault/list",
            "download": "/api/v1/vault/download/{filename}",
        },
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "absa-vault-generator",
        "timestamp": datetime.now().isoformat(),
        "output_dir": OUTPUT_DIR,
        "output_dir_exists": os.path.exists(OUTPUT_DIR),
    }


@app.post("/api/v1/vault/generate", response_model=VaultGenerationResponse)
async def generate_vault(
    request: VaultGenerationRequest, background_tasks: BackgroundTasks
):
    """
    Generate ABSA Sovereign Perpetual Vault documentation

    This endpoint generates a complete vault documentation package including:
    - Vault Certificate
    - 30-Day Bank Verifiable Ledger
    - ABSA Issued Certificate
    - SSSI Documentation
    - SARB Certificate
    - Treasury Certificate
    - FIC Certificate
    - ACB Certificate
    - Blockscreen PNG
    - Consolidated PDF
    """
    try:
        original_dir = os.getcwd()
        os.chdir(OUTPUT_DIR)

        generator = ABSASovereignVaultGenerator()

        print(f"📋 Generating vault for {request.vault_owner}")
        vault_payload = generator.create_vault_api_call()

        generated_files = []

        if request.generate_all:
            print("📋 STEP 1: Generating Vault Certificate")
            cert_file = generator.generate_vault_certificate_pdf()
            generated_files.append(cert_file)

            print("📋 STEP 2: Generating 30-Day Ledger")
            ledger_file = generator.generate_30_day_ledger_pdf()
            generated_files.append(ledger_file)

            print("📋 STEP 3: Generating ABSA Issued Certificate")
            absa_cert_file = generator.generate_absa_issued_certificate_pdf()
            generated_files.append(absa_cert_file)

            print("📋 STEP 4: Generating SSSI Documentation")
            sssi_file = generator.generate_sssi_documentation_pdf()
            generated_files.append(sssi_file)

            print("📋 STEP 5: Generating SARB Certificate")
            sarb_cert_file = generator.generate_sarb_certificate_pdf()
            generated_files.append(sarb_cert_file)

            print("📋 STEP 6: Generating Treasury Certificate")
            treasury_cert_file = generator.generate_treasury_certificate_pdf()
            generated_files.append(treasury_cert_file)

            print("📋 STEP 7: Generating FIC Certificate")
            fic_cert_file = generator.generate_fic_certificate_pdf()
            generated_files.append(fic_cert_file)

            print("📋 STEP 8: Generating ACB Certificate")
            acb_cert_file = generator.generate_acb_certificate_pdf()
            generated_files.append(acb_cert_file)

            print("📋 STEP 9: Generating Blockscreen PNG")
            blockscreen_file = generator.generate_blockscreen_png()
            generated_files.append(blockscreen_file)

            print("📋 STEP 10: Generating Consolidated Documentation")
            consolidated_file = generator.generate_consolidated_pdf(
                cert_file,
                ledger_file,
                absa_cert_file,
                sssi_file,
                blockscreen_file,
                sarb_cert_file,
                treasury_cert_file,
                fic_cert_file,
                acb_cert_file,
            )
            generated_files.append(consolidated_file)

        os.chdir(original_dir)

        return VaultGenerationResponse(
            status="success",
            vault_id=generator.vault_id,
            kore_id=generator.vault_kore_id,
            new_account=generator.new_account_number,
            local_bank_id=generator.local_bank_id,
            timestamp=generator.timestamp.isoformat(),
            files=generated_files,
            message=f"Successfully generated {len(generated_files)} vault documentation files",
        )

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Vault generation failed: {str(e)}"
        )


@app.get("/api/v1/vault/list")
async def list_vaults():
    """List all generated vault documentation files"""
    try:
        files = []
        if os.path.exists(OUTPUT_DIR):
            for filename in os.listdir(OUTPUT_DIR):
                if filename.startswith("ABSA_") and (
                    filename.endswith(".pdf")
                    or filename.endswith(".png")
                    or filename.endswith(".json")
                ):
                    filepath = os.path.join(OUTPUT_DIR, filename)
                    files.append(
                        {
                            "filename": filename,
                            "size": os.path.getsize(filepath),
                            "created": datetime.fromtimestamp(
                                os.path.getctime(filepath)
                            ).isoformat(),
                        }
                    )

        return {
            "status": "success",
            "count": len(files),
            "files": sorted(files, key=lambda x: x["created"], reverse=True),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list files: {str(e)}")


@app.get("/api/v1/vault/download/{filename}")
async def download_file(filename: str):
    """Download a specific vault documentation file"""
    try:
        filepath = os.path.join(OUTPUT_DIR, filename)

        if not os.path.exists(filepath):
            raise HTTPException(status_code=404, detail=f"File not found: {filename}")

        media_type = (
            "application/pdf"
            if filename.endswith(".pdf")
            else (
                "image/png"
                if filename.endswith(".png")
                else (
                    "application/json"
                    if filename.endswith(".json")
                    else "application/octet-stream"
                )
            )
        )

        return FileResponse(filepath, media_type=media_type, filename=filename)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to download file: {str(e)}"
        )


@app.delete("/api/v1/vault/cleanup")
async def cleanup_old_files(days: int = 30):
    """Clean up vault files older than specified days"""
    try:
        deleted_count = 0
        cutoff_time = datetime.now().timestamp() - (days * 24 * 60 * 60)

        if os.path.exists(OUTPUT_DIR):
            for filename in os.listdir(OUTPUT_DIR):
                filepath = os.path.join(OUTPUT_DIR, filename)
                if os.path.getctime(filepath) < cutoff_time:
                    os.remove(filepath)
                    deleted_count += 1

        return {
            "status": "success",
            "deleted_count": deleted_count,
            "message": f"Deleted {deleted_count} files older than {days} days",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
