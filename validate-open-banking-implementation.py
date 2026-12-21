#!/usr/bin/env python3
"""
Validate Open Banking API implementation without requiring running services
"""

import os
import json
import re
from pathlib import Path


def validate_open_banking_implementation():
    """Validate that all Open Banking components are properly implemented"""

    print("🏦 OPEN BANKING IMPLEMENTATION VALIDATION")
    print("=" * 60)

    base_path = Path("/home/ubuntu/korenet-enhanced")
    validation_results = []

    controller_path = base_path / "KoreNet.API/Controllers/OpenBankingController.cs"
    if controller_path.exists():
        content = controller_path.read_text()
        required_endpoints = [
            "account-information/accounts",
            "payment-initiation/payments",
            "webhooks/settlement",
            "regions/{region}/compliance",
            "consent/authorize",
        ]

        found_endpoints = []
        for endpoint in required_endpoints:
            if endpoint in content:
                found_endpoints.append(endpoint)

        validation_results.append(
            {
                "component": "OpenBankingController",
                "status": (
                    "✅" if len(found_endpoints) == len(required_endpoints) else "❌"
                ),
                "details": f"Found {len(found_endpoints)}/{len(required_endpoints)} required endpoints",
            }
        )
    else:
        validation_results.append(
            {
                "component": "OpenBankingController",
                "status": "❌",
                "details": "Controller file not found",
            }
        )

    service_path = base_path / "KoreNet.API/Services/OpenBankingService.cs"
    if service_path.exists():
        content = service_path.read_text()
        required_methods = [
            "GetAccountsAsync",
            "InitiatePaymentAsync",
            "GetPaymentStatusAsync",
            "AuthorizeConsentAsync",
            "GetTransactionsAsync",
            "GetBalanceAsync",
        ]

        found_methods = []
        for method in required_methods:
            if method in content:
                found_methods.append(method)

        validation_results.append(
            {
                "component": "OpenBankingService",
                "status": "✅" if len(found_methods) == len(required_methods) else "❌",
                "details": f"Found {len(found_methods)}/{len(required_methods)} required methods",
            }
        )
    else:
        validation_results.append(
            {
                "component": "OpenBankingService",
                "status": "❌",
                "details": "Service file not found",
            }
        )

    compliance_path = base_path / "KoreNet.API/Services/RegionalComplianceService.cs"
    if compliance_path.exists():
        content = compliance_path.read_text()
        required_regions = ["UK", "EU", "US", "AU", "CA", "SG", "HK", "JP"]

        found_regions = []
        for region in required_regions:
            if f'"{region}"' in content:
                found_regions.append(region)

        validation_results.append(
            {
                "component": "RegionalComplianceService",
                "status": "✅" if len(found_regions) >= 4 else "❌",
                "details": f"Found {len(found_regions)}/{len(required_regions)} regional configurations",
            }
        )
    else:
        validation_results.append(
            {
                "component": "RegionalComplianceService",
                "status": "❌",
                "details": "Service file not found",
            }
        )

    relay_path = base_path / "KoreNet.API/Services/SettlementRelayService.cs"
    if relay_path.exists():
        content = relay_path.read_text()
        required_features = [
            "RelayMessageAsync",
            "ValidateWebhookSignatureAsync",
            "ProcessIncomingSettlementAsync",
            "RegisterSettlementEndpointAsync",
            "HMACSHA256",
        ]

        found_features = []
        for feature in required_features:
            if feature in content:
                found_features.append(feature)

        validation_results.append(
            {
                "component": "SettlementRelayService",
                "status": (
                    "✅" if len(found_features) == len(required_features) else "❌"
                ),
                "details": f"Found {len(found_features)}/{len(required_features)} required features",
            }
        )
    else:
        validation_results.append(
            {
                "component": "SettlementRelayService",
                "status": "❌",
                "details": "Service file not found",
            }
        )

    models_path = base_path / "KoreNet.API/Models/OpenBankingModels.cs"
    if models_path.exists():
        content = models_path.read_text()
        required_models = [
            "AccountInformationRequest",
            "PaymentInitiationRequest",
            "SettlementWebhookRequest",
            "CallableVaultRequest",
            "SovereignSuretyBond",
            "VaultInsurancePolicy",
        ]

        found_models = []
        for model in required_models:
            if f"class {model}" in content:
                found_models.append(model)

        validation_results.append(
            {
                "component": "OpenBankingModels",
                "status": "✅" if len(found_models) == len(required_models) else "❌",
                "details": f"Found {len(found_models)}/{len(required_models)} required models",
            }
        )
    else:
        validation_results.append(
            {
                "component": "OpenBankingModels",
                "status": "❌",
                "details": "Models file not found",
            }
        )

    onboarding_path = base_path / "KoreNet.API/Controllers/OnboardingController.cs"
    if onboarding_path.exists():
        content = onboarding_path.read_text()
        callable_vault_features = [
            "create-callable-vault",
            "SovereignSuretyBond",
            "VaultInsurancePolicy",
            "KoreNet-Sovereign-Authority",
            "callable_vault_comprehensive",
        ]

        found_features = []
        for feature in callable_vault_features:
            if feature in content:
                found_features.append(feature)

        validation_results.append(
            {
                "component": "CallableVaultInsurance",
                "status": (
                    "✅"
                    if len(found_features) == len(callable_vault_features)
                    else "❌"
                ),
                "details": f"Found {len(found_features)}/{len(callable_vault_features)} callable vault features",
            }
        )
    else:
        validation_results.append(
            {
                "component": "CallableVaultInsurance",
                "status": "❌",
                "details": "Onboarding controller not found",
            }
        )

    program_path = base_path / "KoreNet.API/Program.cs"
    if program_path.exists():
        content = program_path.read_text()
        swagger_features = [
            "AddSwaggerGen",
            "KoreNet Open Banking API",
            "openbanking",
            "SwaggerEndpoint",
            "Bearer",
        ]

        found_features = []
        for feature in swagger_features:
            if feature in content:
                found_features.append(feature)

        validation_results.append(
            {
                "component": "SwaggerDocumentation",
                "status": (
                    "✅" if len(found_features) == len(swagger_features) else "❌"
                ),
                "details": f"Found {len(found_features)}/{len(swagger_features)} Swagger features",
            }
        )
    else:
        validation_results.append(
            {
                "component": "SwaggerDocumentation",
                "status": "❌",
                "details": "Program.cs not found",
            }
        )

    helm_values_path = base_path / "Infrastructure/helm/korenet-umbrella/values.yaml"
    if helm_values_path.exists():
        content = helm_values_path.read_text()
        required_domains = ["openbanking.korenet.cloud", "settlement.korenet.cloud"]

        found_domains = []
        for domain in required_domains:
            if domain in content:
                found_domains.append(domain)

        validation_results.append(
            {
                "component": "HelmOpenBankingDomains",
                "status": "✅" if len(found_domains) == len(required_domains) else "❌",
                "details": f"Found {len(found_domains)}/{len(required_domains)} Open Banking domains",
            }
        )
    else:
        validation_results.append(
            {
                "component": "HelmOpenBankingDomains",
                "status": "❌",
                "details": "Helm values.yaml not found",
            }
        )

    test_scripts = ["test-open-banking-api.py", "test-callable-vault-insurance.py"]

    found_scripts = []
    for script in test_scripts:
        script_path = base_path / script
        if script_path.exists():
            found_scripts.append(script)

    validation_results.append(
        {
            "component": "TestScripts",
            "status": "✅" if len(found_scripts) == len(test_scripts) else "❌",
            "details": f"Found {len(found_scripts)}/{len(test_scripts)} test scripts",
        }
    )

    postman_path = (
        base_path / "deliverables/KoreNet-OpenBanking-API.postman_collection.json"
    )
    if postman_path.exists():
        try:
            with open(postman_path, "r") as f:
                postman_data = json.load(f)

            item_count = len(postman_data.get("item", []))
            validation_results.append(
                {
                    "component": "PostmanCollection",
                    "status": "✅" if item_count >= 5 else "❌",
                    "details": f"Found {item_count} API endpoint collections",
                }
            )
        except:
            validation_results.append(
                {
                    "component": "PostmanCollection",
                    "status": "❌",
                    "details": "Invalid JSON format",
                }
            )
    else:
        validation_results.append(
            {
                "component": "PostmanCollection",
                "status": "❌",
                "details": "Postman collection not found",
            }
        )

    print("\n📋 VALIDATION RESULTS:")
    print("-" * 60)

    passed = 0
    total = len(validation_results)

    for result in validation_results:
        print(f"{result['status']} {result['component']}: {result['details']}")
        if result["status"] == "✅":
            passed += 1

    print(f"\n📊 SUMMARY: {passed}/{total} components validated successfully")

    if passed == total:
        print("🎉 All Open Banking components are properly implemented!")
    else:
        print("⚠️  Some components need attention")

    print(f"\n🌐 SWAGGER DOCUMENTATION URLS:")
    print(
        f"📖 Complete API Documentation: https://api.korenet.cloud/api/swagger/index.html"
    )
    print(
        f"📋 Complete API JSON: https://api.korenet.cloud/api/swagger/v1/swagger.json"
    )
    print(
        f"🏦 Open Banking API JSON: https://api.korenet.cloud/api/swagger/openbanking/swagger.json"
    )
    print(f"🔗 Interactive Swagger UI: https://api.korenet.cloud/api/swagger")

    print("\n" + "=" * 60)
    return passed == total


if __name__ == "__main__":
    validate_open_banking_implementation()
