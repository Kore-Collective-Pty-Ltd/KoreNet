import json
import sys
from datetime import datetime, timedelta


class ComplianceValidator:
    def __init__(self, rules_file="config/compliance_rules.json"):
        with open(rules_file, "r") as f:
            self.rules = json.load(f)

    def validate_kyc(self, settlement_data):
        """Validate Know Your Customer (KYC) compliance requirements"""
        errors = []
        compliance = settlement_data["compliance"]

        if compliance["kycStatus"] != "APPROVED":
            errors.append("KYC status must be APPROVED")

        kyc_expiry = datetime.fromisoformat(
            compliance["kycExpiry"].replace("Z", "+00:00")
        )
        if kyc_expiry < datetime.now(kyc_expiry.tzinfo):
            errors.append("KYC has expired")

        return errors

    def validate_aml(self, settlement_data):
        """Validate Anti-Money Laundering (AML) screening requirements"""
        errors = []
        compliance = settlement_data["compliance"]

        if compliance["amlScreening"] != "CLEARED":
            errors.append("AML screening must be CLEARED")

        if compliance["sanctionsCheck"] != "CLEARED":
            errors.append("Sanctions check must be CLEARED")

        if compliance["pepCheck"] != "CLEARED":
            errors.append("PEP check must be CLEARED")

        aml_timestamp = datetime.fromisoformat(
            compliance["amlTimestamp"].replace("Z", "+00:00")
        )
        if datetime.now(aml_timestamp.tzinfo) - aml_timestamp > timedelta(days=1):
            errors.append("AML screening is stale (older than 24 hours)")

        return errors

    def validate_transaction_limits(self, settlement_data):
        """Validate transaction amount against configured limits"""
        errors = []
        amount = float(settlement_data["settlement"]["amount"])
        currency = settlement_data["settlement"]["currency"]

        if currency in self.rules["transactionLimits"]["single"]:
            limit = self.rules["transactionLimits"]["single"][currency]
            if amount > limit:
                errors.append(
                    f"Transaction exceeds single transaction limit: {amount} > {limit}"
                )

        return errors

    def validate_dual_approval(self, settlement_data):
        """Validate dual approval requirements for high-value transactions"""
        errors = []
        amount = float(settlement_data["settlement"]["amount"])
        currency = settlement_data["settlement"]["currency"]

        if currency in self.rules["dualApprovalThresholds"]:
            threshold = self.rules["dualApprovalThresholds"][currency]
            if amount >= threshold:
                if not settlement_data["operations"].get("approverSignature"):
                    errors.append(f"Dual approval required for amounts >= {threshold}")

        return errors

    def validate_basel_compliance(self, settlement_data):
        """Validate Basel III capital adequacy and liquidity requirements"""
        errors = []
        vault = settlement_data["vault"]

        reserve_ratio = float(vault["reserveRatio"])
        minimum_reserve = float(vault["minimumReserve"])

        if reserve_ratio < self.rules["baselIIICompliance"]["minimumReserveRatio"]:
            errors.append(f"Reserve ratio below Basel III minimum: {reserve_ratio}")

        return errors

    def validate_all(self, settlement_data):
        """Run all compliance validation checks and return combined results"""
        all_errors = []

        all_errors.extend(self.validate_kyc(settlement_data))
        all_errors.extend(self.validate_aml(settlement_data))
        all_errors.extend(self.validate_transaction_limits(settlement_data))
        all_errors.extend(self.validate_dual_approval(settlement_data))
        all_errors.extend(self.validate_basel_compliance(settlement_data))

        return all_errors


def main():
    if len(sys.argv) < 2:
        print("Usage: python compliance_validator.py <settlement_file.json>")
        sys.exit(1)

    settlement_file = sys.argv[1]

    try:
        with open(settlement_file, "r") as f:
            settlement_data = json.load(f)

        validator = ComplianceValidator()
        errors = validator.validate_all(settlement_data)

        if errors:
            print("❌ Compliance validation failed:")
            for error in errors:
                print(f"  - {error}")
            sys.exit(1)
        else:
            print("✅ All compliance checks passed")
            sys.exit(0)

    except Exception as e:
        print(f"❌ Validation error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
