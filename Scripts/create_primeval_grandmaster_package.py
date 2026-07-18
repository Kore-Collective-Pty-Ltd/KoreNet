#!/usr/bin/env python3
"""
JPM PRIMEVAL SOURCE Codex - Grandmaster ZIP Package Creator

This script creates a comprehensive deployment package containing:
- All Primeval modules, engines, simulators
- Dockerfiles, Helm charts, Bicep templates
- CI/CD pipelines
- Primeval Key Vault harmonization map
- All 144-volume binders (placeholder for generation)
- Regulator Primeval visuals
- OmniView Primeval assets

Kore Collective Pty Ltd
Registration Number: 2020/118214/07
Version: 7.7.7
"""

import datetime
import json
import os
import shutil
import sys
import zipfile
from datetime import timezone
from pathlib import Path


class PrimevalGrandmasterPackageCreator:
    """Creates the Grandmaster ZIP package for JPM Primeval Source Codex."""

    def __init__(self, repo_root: str, output_dir: str):
        self.repo_root = Path(repo_root)
        self.output_dir = Path(output_dir)
        self.package_name = f"korenet_primeval_grandmaster_{datetime.datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        self.package_dir = self.output_dir / self.package_name
        self.version = "7.7.7"

    def create_package(self) -> str:
        """Create the complete Grandmaster ZIP package."""
        print(f"Creating JPM Primeval Source Grandmaster Package v{self.version}")
        print("=" * 60)

        self.package_dir.mkdir(parents=True, exist_ok=True)

        self._copy_module_source()
        self._copy_helm_charts()
        self._copy_bicep_templates()
        self._copy_cicd_pipelines()
        self._create_key_vault_harmonization_map()
        self._create_volume_placeholders()
        self._create_regulator_pack_templates()
        self._create_omniview_assets()
        self._create_deployment_scripts()
        self._create_readme()
        self._create_manifest()

        zip_path = self._create_zip()

        print("=" * 60)
        print(f"Grandmaster Package created: {zip_path}")
        return str(zip_path)

    def _copy_module_source(self):
        """Copy JPMPrimevalSource.Module source code."""
        print("Copying module source code...")
        src = self.repo_root / "JPMPrimevalSource.Module"
        dst = self.package_dir / "modules" / "JPMPrimevalSource.Module"

        if src.exists():
            shutil.copytree(
                src,
                dst,
                ignore=shutil.ignore_patterns(
                    "bin", "obj", "*.user", ".vs", "*.lock.json"
                ),
            )
        else:
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "README.md").write_text(
                "# JPMPrimevalSource.Module\n\nModule source to be added.\n"
            )

    def _copy_helm_charts(self):
        """Copy Helm charts for deployment."""
        print("Copying Helm charts...")
        src = (
            self.repo_root
            / "Infrastructure"
            / "helm"
            / "korenet-umbrella"
            / "charts"
            / "jpm-primeval-source"
        )
        dst = self.package_dir / "helm" / "jpm-primeval-source"

        if src.exists():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.tgz"))
        else:
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "README.md").write_text("# Helm Chart\n\nHelm chart to be added.\n")

    def _copy_bicep_templates(self):
        """Copy Bicep templates for Azure infrastructure."""
        print("Copying Bicep templates...")
        src = self.repo_root / "Infrastructure" / "bicep" / "jpm-primeval-source"
        dst = self.package_dir / "bicep"

        if src.exists():
            shutil.copytree(src, dst)
        else:
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "README.md").write_text(
                "# Bicep Templates\n\nBicep templates to be added.\n"
            )

    def _copy_cicd_pipelines(self):
        """Copy CI/CD pipeline configurations."""
        print("Copying CI/CD pipelines...")
        dst = self.package_dir / "cicd"
        dst.mkdir(parents=True, exist_ok=True)

        workflow_src = (
            self.repo_root / ".github" / "workflows" / "jpm-primeval-source-deploy.yml"
        )
        if workflow_src.exists():
            shutil.copy(workflow_src, dst / "jpm-primeval-source-deploy.yml")

        azure_pipeline = {
            "trigger": {
                "branches": {"include": ["main", "devin/*"]},
                "paths": {"include": ["JPMPrimevalSource.Module/**"]},
            },
            "pool": {"vmImage": "ubuntu-latest"},
            "variables": {
                "imageRepository": "jpm-primeval-source",
                "containerRegistry": "korenetsacr.azurecr.io",
                "dockerfilePath": "JPMPrimevalSource.Module/Dockerfile",
                "tag": "$(Build.BuildId)",
            },
            "stages": [
                {
                    "stage": "Build",
                    "jobs": [
                        {
                            "job": "Build",
                            "steps": [
                                {
                                    "task": "Docker@2",
                                    "inputs": {
                                        "command": "buildAndPush",
                                        "repository": "$(imageRepository)",
                                        "dockerfile": "$(dockerfilePath)",
                                        "containerRegistry": "$(containerRegistry)",
                                        "tags": "$(tag)",
                                    },
                                }
                            ],
                        }
                    ],
                },
                {
                    "stage": "Deploy",
                    "dependsOn": "Build",
                    "jobs": [
                        {
                            "job": "Deploy",
                            "steps": [
                                {
                                    "task": "HelmDeploy@0",
                                    "inputs": {
                                        "connectionType": "Azure Resource Manager",
                                        "azureSubscription": "KoreNet-Production",
                                        "azureResourceGroup": "korenetprod",
                                        "kubernetesCluster": "akskoreneet",
                                        "namespace": "default",
                                        "command": "upgrade",
                                        "chartType": "FilePath",
                                        "chartPath": "Infrastructure/helm/korenet-umbrella/charts/jpm-primeval-source",
                                        "releaseName": "jpm-primeval-source",
                                        "overrideValues": "image.tag=$(tag)",
                                    },
                                }
                            ],
                        }
                    ],
                },
            ],
        }

        import yaml

        (dst / "azure-pipelines.yml").write_text(
            yaml.dump(azure_pipeline, default_flow_style=False)
            if "yaml" in dir()
            else json.dumps(azure_pipeline, indent=2)
        )

    def _create_key_vault_harmonization_map(self):
        """Create the Primeval Key Vault harmonization map."""
        print("Creating Key Vault harmonization map...")
        dst = self.package_dir / "config"
        dst.mkdir(parents=True, exist_ok=True)

        harmonization_map = {
            "version": self.version,
            "generatedAt": datetime.datetime.now(timezone.utc).isoformat(),
            "keyVault": {
                "name": "korenet-kv",
                "resourceGroup": "korenetprod",
                "subscription": "KoreNet-Production",
            },
            "primevalDomains": {
                "primeval-escrow": {
                    "keyName": "primeval-escrow-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify", "encrypt", "decrypt"],
                    "rotationPolicy": "90days",
                },
                "primeval-settlement": {
                    "keyName": "primeval-settlement-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify"],
                    "rotationPolicy": "90days",
                },
                "primeval-governance": {
                    "keyName": "primeval-governance-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify"],
                    "rotationPolicy": "90days",
                },
                "primeval-compliance": {
                    "keyName": "primeval-compliance-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify"],
                    "rotationPolicy": "90days",
                },
                "primeval-audit": {
                    "keyName": "primeval-audit-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify"],
                    "rotationPolicy": "90days",
                },
                "primeval-visibility": {
                    "keyName": "primeval-visibility-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": ["sign", "verify", "encrypt", "decrypt"],
                    "rotationPolicy": "90days",
                },
                "primeval-sovereign": {
                    "keyName": "primeval-sovereign-key",
                    "keyType": "RSA-HSM",
                    "keySize": 4096,
                    "operations": [
                        "sign",
                        "verify",
                        "encrypt",
                        "decrypt",
                        "wrapKey",
                        "unwrapKey",
                    ],
                    "rotationPolicy": "180days",
                },
            },
            "secrets": {
                "primeval-mode": "PRODUCTION",
                "primeval-version": self.version,
                "primeval-total-volumes": "144",
                "primeval-total-steps": "3003",
                "primeval-total-phases": "21",
            },
            "certificates": {
                "primeval-tls": {
                    "subject": "CN=primeval.korenet.cloud",
                    "issuer": "korenet-ca",
                    "validityMonths": 12,
                },
                "primeval-grpc-tls": {
                    "subject": "CN=primeval-grpc.korenet.cloud",
                    "issuer": "korenet-ca",
                    "validityMonths": 12,
                },
            },
            "accessPolicies": {
                "jpm-primeval-source-identity": {
                    "permissions": {
                        "keys": ["get", "list", "sign", "verify"],
                        "secrets": ["get", "list"],
                        "certificates": ["get", "list"],
                    }
                }
            },
        }

        (dst / "primeval_key_vault_harmonization_map.json").write_text(
            json.dumps(harmonization_map, indent=2)
        )

    def _create_volume_placeholders(self):
        """Create placeholder structure for 144 volumes."""
        raise RuntimeError(
            "Production enforcement: PrimevalBinderService is required for volume PDF generation. "
            "No placeholder text files allowed in production packages. "
            "Configure PRIMEVAL_BINDER_SERVICE_URL and related env vars."
        )

    def _create_regulator_pack_templates(self):
        """Create regulator pack templates for all 5 regulators."""
        print("Creating regulator pack templates...")
        dst = self.package_dir / "regulator_packs"
        dst.mkdir(parents=True, exist_ok=True)

        regulators = {
            "SARB": {
                "name": "South African Reserve Bank",
                "jurisdiction": "South Africa",
                "currency": "ZAR",
                "framework": "Financial Sector Regulation Act (FSRA)",
                "documents": [
                    "Exchange Control Declaration",
                    "Cross-Border Payment Authorization",
                    "AML/CFT Compliance Certificate",
                    "FICA Verification Report",
                    "Balance of Payments Reporting Form",
                    "Authorized Dealer Confirmation",
                ],
            },
            "BOA": {
                "name": "Bank of America Regulatory Compliance",
                "jurisdiction": "United States",
                "currency": "USD",
                "framework": "Dodd-Frank Act / BSA/AML",
                "documents": [
                    "SAR Filing (if applicable)",
                    "CTR Filing (if applicable)",
                    "OFAC Screening Report",
                    "CIP Verification",
                    "Beneficial Ownership Declaration",
                    "Wire Transfer Documentation",
                ],
            },
            "AFRA": {
                "name": "African Financial Regulatory Authority",
                "jurisdiction": "Pan-African",
                "currency": "MULTI",
                "framework": "African Union Financial Integration Framework",
                "documents": [
                    "Pan-African Payment System Authorization",
                    "AfCFTA Trade Finance Documentation",
                    "Regional AML Compliance Certificate",
                    "Cross-Border Settlement Agreement",
                    "Central Bank Correspondent Authorization",
                ],
            },
            "ACB": {
                "name": "African Central Bank",
                "jurisdiction": "Continental Africa",
                "currency": "XAF/XOF",
                "framework": "CEMAC/WAEMU Monetary Framework",
                "documents": [
                    "Central Bank Authorization Letter",
                    "Monetary Zone Compliance Certificate",
                    "Foreign Exchange Declaration",
                    "Capital Movement Authorization",
                    "Regional Integration Compliance Report",
                ],
            },
            "BIS": {
                "name": "Bank for International Settlements",
                "jurisdiction": "International",
                "currency": "SDR",
                "framework": "Basel III / CPMI-IOSCO",
                "documents": [
                    "Basel III Capital Adequacy Report",
                    "Liquidity Coverage Ratio Documentation",
                    "Net Stable Funding Ratio Report",
                    "Systemically Important Institution Declaration",
                    "Cross-Border Resolution Plan",
                    "CPMI-IOSCO Principles Compliance",
                ],
            },
        }

        for code, info in regulators.items():
            reg_dir = dst / code.lower()
            reg_dir.mkdir(exist_ok=True)

            (reg_dir / "config.json").write_text(
                json.dumps(
                    {
                        "code": code,
                        "name": info["name"],
                        "jurisdiction": info["jurisdiction"],
                        "currency": info["currency"],
                        "complianceFramework": info["framework"],
                        "requiredDocuments": info["documents"],
                        "version": self.version,
                    },
                    indent=2,
                )
            )

            (reg_dir / "template.md").write_text(
                f"# {code} Primeval Regulator Pack\n\n"
                f"**Regulator:** {info['name']}\n"
                f"**Jurisdiction:** {info['jurisdiction']}\n"
                f"**Currency:** {info['currency']}\n"
                f"**Framework:** {info['framework']}\n\n"
                f"## Required Documents\n\n"
                + "\n".join(f"- {doc}" for doc in info["documents"])
                + f"\n\n## Digital Signatures\n\n"
                f"- BW Maiden Governor\n"
                f"- Kore Society Sovereign DAO Cooperative\n"
                f"- General Benjii\n"
                f"- Notary Public\n"
            )

    def _create_omniview_assets(self):
        """Create OmniView Primeval assets."""
        print("Creating OmniView Primeval assets...")
        dst = self.package_dir / "omniview_assets"
        dst.mkdir(parents=True, exist_ok=True)

        dashboard_config = {
            "version": self.version,
            "mode": "PRIMEVAL",
            "dashboards": {
                "main": {
                    "title": "JPM Primeval Source Dashboard",
                    "panels": [
                        {"id": "flow-status", "type": "status", "title": "Flow Status"},
                        {
                            "id": "step-progress",
                            "type": "progress",
                            "title": "Step Progress (3,003 steps)",
                        },
                        {
                            "id": "phase-overview",
                            "type": "phases",
                            "title": "Phase Overview (21 phases)",
                        },
                        {
                            "id": "volume-generation",
                            "type": "volumes",
                            "title": "Volume Generation (144 volumes)",
                        },
                        {
                            "id": "regulator-packs",
                            "type": "regulators",
                            "title": "Regulator Packs",
                        },
                        {
                            "id": "field-states",
                            "type": "fields",
                            "title": "Active Field States",
                        },
                        {
                            "id": "harmonic-sync",
                            "type": "harmonics",
                            "title": "Harmonic Synchronization",
                        },
                        {
                            "id": "governance-decisions",
                            "type": "governance",
                            "title": "Governance Decisions",
                        },
                    ],
                },
                "engines": {
                    "title": "Primeval Engines Monitor",
                    "panels": [
                        {
                            "id": "field-engine",
                            "type": "engine",
                            "title": "Primeval Field Engine",
                        },
                        {
                            "id": "distinction-renderer",
                            "type": "engine",
                            "title": "Distinction Renderer",
                        },
                        {
                            "id": "impulse-organizer",
                            "type": "engine",
                            "title": "Impulse Organizer",
                        },
                        {
                            "id": "continuity-harmonic",
                            "type": "engine",
                            "title": "Continuity Harmonic",
                        },
                        {
                            "id": "direction-lattice",
                            "type": "engine",
                            "title": "Direction Lattice",
                        },
                        {
                            "id": "value-precursor",
                            "type": "engine",
                            "title": "Value Precursor Engine",
                        },
                    ],
                },
            },
            "themes": {
                "primeval": {
                    "primary": "#1a0a2e",
                    "secondary": "#4a2c6e",
                    "accent": "#7b4fa0",
                    "background": "#0d0517",
                    "text": "#ffffff",
                }
            },
        }

        (dst / "dashboard_config.json").write_text(
            json.dumps(dashboard_config, indent=2)
        )

        (dst / "styles.css").write_text(
            """
/* JPM Primeval Source OmniView Styles */
:root {
    --primeval-primary: #1a0a2e;
    --primeval-secondary: #4a2c6e;
    --primeval-accent: #7b4fa0;
    --primeval-background: #0d0517;
    --primeval-text: #ffffff;
}

.primeval-dashboard {
    background: var(--primeval-background);
    color: var(--primeval-text);
    font-family: 'Segoe UI', system-ui, sans-serif;
}

.primeval-panel {
    background: linear-gradient(135deg, var(--primeval-primary), var(--primeval-secondary));
    border-radius: 8px;
    padding: 16px;
    margin: 8px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
}

.primeval-title {
    font-size: 24px;
    font-weight: bold;
    color: var(--primeval-accent);
    margin-bottom: 16px;
}

.primeval-progress {
    height: 8px;
    background: rgba(255, 255, 255, 0.2);
    border-radius: 4px;
    overflow: hidden;
}

.primeval-progress-bar {
    height: 100%;
    background: linear-gradient(90deg, var(--primeval-accent), #a855f7);
    transition: width 0.3s ease;
}
"""
        )

    def _create_deployment_scripts(self):
        """Create deployment scripts."""
        print("Creating deployment scripts...")
        dst = self.package_dir / "scripts"
        dst.mkdir(parents=True, exist_ok=True)

        deploy_script = """#!/bin/bash
# JPM Primeval Source Deployment Script
# Kore Collective Pty Ltd - Registration Number: 2020/118214/07
# Version: 7.7.7

set -e

NAMESPACE="${NAMESPACE:-default}"
RELEASE_NAME="${RELEASE_NAME:-jpm-primeval-source}"
IMAGE_TAG="${IMAGE_TAG:-7.7.7}"
REGISTRY="${REGISTRY:-korenetsacr.azurecr.io}"

echo "=========================================="
echo "JPM Primeval Source Deployment"
echo "Version: ${IMAGE_TAG}"
echo "Namespace: ${NAMESPACE}"
echo "=========================================="

# Check prerequisites
command -v kubectl >/dev/null 2>&1 || { echo "kubectl required but not installed."; exit 1; }
command -v helm >/dev/null 2>&1 || { echo "helm required but not installed."; exit 1; }

# Deploy using Helm
echo "Deploying JPM Primeval Source..."
helm upgrade --install ${RELEASE_NAME} ../helm/jpm-primeval-source \\
    --namespace ${NAMESPACE} \\
    --set image.repository=${REGISTRY}/jpm-primeval-source \\
    --set image.tag=${IMAGE_TAG} \\
    --set primevalConfig.flowEngine.enabled=true \\
    --set primevalConfig.binderService.enabled=true \\
    --set primevalConfig.regulatorPacks.sarb.enabled=true \\
    --set primevalConfig.regulatorPacks.boa.enabled=true \\
    --set primevalConfig.regulatorPacks.afra.enabled=true \\
    --set primevalConfig.regulatorPacks.acb.enabled=true \\
    --set primevalConfig.regulatorPacks.bis.enabled=true \\
    --set primevalConfig.integrations.omniview.enabled=true \\
    --set primevalConfig.integrations.uvlick.enabled=true \\
    --set primevalConfig.integrations.krpt.enabled=true \\
    --set primevalConfig.integrations.sentinel.enabled=true \\
    --wait \\
    --timeout 10m

# Verify deployment
echo "Verifying deployment..."
kubectl rollout status deployment/${RELEASE_NAME} -n ${NAMESPACE} --timeout=300s

echo "=========================================="
echo "Deployment Complete!"
echo "=========================================="
kubectl get pods -n ${NAMESPACE} -l app.kubernetes.io/name=jpm-primeval-source
kubectl get svc -n ${NAMESPACE} ${RELEASE_NAME}
kubectl get ingress -n ${NAMESPACE} ${RELEASE_NAME}
"""

        (dst / "deploy_primeval.sh").write_text(deploy_script)
        os.chmod(dst / "deploy_primeval.sh", 0o755)

        generate_volumes_script = """#!/usr/bin/env python3
# Generate all 144 Primeval Source volumes
# Requires: reportlab

import os
import sys

def main():
    print("Volume generation requires the JPMPrimevalSource.Module service.")
    print("Use the API endpoint: POST /api/PrimevalSource/binder/generate")
    print("Or run the service locally and call the PrimevalBinderService.")

if __name__ == "__main__":
    main()
"""

        (dst / "generate_volumes.py").write_text(generate_volumes_script)
        os.chmod(dst / "generate_volumes.py", 0o755)

    def _create_readme(self):
        """Create README documentation."""
        print("Creating README...")

        readme = f"""# JPM PRIMEVAL SOURCE Codex - Grandmaster Package

**Kore Collective Pty Ltd**
Registration Number: 2020/118214/07
Version: {self.version}

## Overview

This Grandmaster Package contains the complete JPM PRIMEVAL SOURCE Codex implementation for KoreNet, including:

- **144-Volume Primeval Source Binder** - Cinematic interactive PDF documentation
- **6 Primeval Engines** - Core processing engines for the Primeval Flow
- **3,003-Step Primeval Flow** - Configuration-driven workflow engine
- **5 Regulator Primeval Packs** - SARB, BoA, AFRA, ACB, BIS compliance packages
- **Integration Services** - OmniView, UV-LICK, KRPT, Sentinel

## Package Contents

```
{self.package_name}/
├── modules/                    # Source code
│   └── JPMPrimevalSource.Module/
├── helm/                       # Helm charts
│   └── jpm-primeval-source/
├── bicep/                      # Azure Bicep templates
├── cicd/                       # CI/CD pipelines
├── config/                     # Configuration files
│   └── primeval_key_vault_harmonization_map.json
├── volumes/                    # 144-volume placeholders
│   ├── book_01/ - book_12/
│   └── volume_index.json
├── regulator_packs/            # Regulator templates
│   ├── sarb/
│   ├── boa/
│   ├── afra/
│   ├── acb/
│   └── bis/
├── omniview_assets/            # OmniView dashboard assets
├── scripts/                    # Deployment scripts
│   ├── deploy_primeval.sh
│   └── generate_volumes.py
├── README.md
└── manifest.json
```

## Prerequisites

- Kubernetes cluster (AKS recommended)
- Helm 3.x
- kubectl configured for your cluster
- Azure CLI (for Bicep deployments)
- .NET 9.0 SDK (for local development)
- Python 3.x with reportlab (for PDF generation)

## Deployment

### Quick Start

```bash
cd scripts
./deploy_primeval.sh
```

### Manual Deployment

```bash
# Deploy Helm chart
helm upgrade --install jpm-primeval-source helm/jpm-primeval-source \\
    --namespace default \\
    --set image.tag={self.version}

# Deploy Azure infrastructure
az deployment group create \\
    --resource-group korenetprod \\
    --template-file bicep/main.bicep \\
    --parameters bicep/parameters.prod.json
```

## API Endpoints

- **Health**: `GET /health`, `/health/ready`, `/health/live`, `/health/omniversal`
- **Flow**: `POST /api/PrimevalSource/flow/initialize`, `/flow/{{id}}/execute`
- **Binder**: `POST /api/PrimevalSource/binder/generate`
- **Regulators**: `POST /api/PrimevalSource/regulator/{{code}}/pack`
- **OmniView**: `GET /api/PrimevalSource/omniview/dashboard`
- **LICK**: `POST /api/PrimevalSource/lick/authenticate`
- **Sentinel**: `POST /api/PrimevalSource/sentinel/request`

## Digital Signatures

All documents are digitally signed by:
- BW Maiden Governor
- Kore Society Sovereign DAO Cooperative
- General Benjii
- Notary Public

## Support

For support, contact: support@korenet.cloud

## License

Proprietary - Kore Collective Pty Ltd
"""

        (self.package_dir / "README.md").write_text(readme)

    def _create_manifest(self):
        """Create package manifest."""
        print("Creating manifest...")

        manifest = {
            "name": "JPM Primeval Source Codex Grandmaster Package",
            "version": self.version,
            "createdAt": datetime.datetime.now(timezone.utc).isoformat(),
            "organization": {
                "name": "Kore Collective Pty Ltd",
                "registrationNumber": "2020/118214/07",
            },
            "components": {
                "modules": ["JPMPrimevalSource.Module"],
                "engines": [
                    "kore-primeval-field-engine",
                    "kore-distinction-renderer",
                    "kore-impulse-organizer",
                    "kore-continuity-harmonic",
                    "kore-direction-lattice",
                    "kore-value-precursor-engine",
                ],
                "integrations": ["OmniView", "UV-LICK", "KRPT", "Sentinel"],
                "regulatorPacks": ["SARB", "BOA", "AFRA", "ACB", "BIS"],
            },
            "statistics": {
                "totalVolumes": 144,
                "totalBooks": 12,
                "totalSteps": 3003,
                "totalPhases": 21,
                "regulatorPacks": 5,
            },
            "deployment": {
                "kubernetes": True,
                "helm": True,
                "bicep": True,
                "cicd": True,
            },
            "signatures": [
                "BW Maiden Governor",
                "Kore Society Sovereign DAO Cooperative",
                "General Benjii",
                "Notary Public",
            ],
        }

        (self.package_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    def _create_zip(self) -> Path:
        """Create the final ZIP package."""
        print("Creating ZIP package...")
        zip_path = self.output_dir / f"{self.package_name}.zip"

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(self.package_dir):
                for file in files:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(self.package_dir.parent)
                    zipf.write(file_path, arcname)

        shutil.rmtree(self.package_dir)

        return zip_path


def main():
    repo_root = os.environ.get("KORENET_REPO_ROOT", "/home/ubuntu/repos/KoreNet")
    output_dir = os.environ.get("OUTPUT_DIR", "/home/ubuntu/repos/KoreNet/output")

    creator = PrimevalGrandmasterPackageCreator(repo_root, output_dir)
    zip_path = creator.create_package()

    print(f"\nGrandmaster Package: {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
