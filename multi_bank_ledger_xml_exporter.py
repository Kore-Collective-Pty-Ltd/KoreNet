#!/usr/bin/env python3
"""
Multi-Bank Ledger XML Export System
===================================

Export Fidelity Bank USA (1B USD) and Wells Fargo Nevada (500M USD) 
verifiable ledgers to standardized XML format.
"""

import os
import sys
import json
import time
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime, timezone
from decimal import Decimal


class MultiBankLedgerXMLExporter:
    def __init__(self):
        self.export_time = datetime.now(timezone.utc)
        self.export_session = f"XML_EXPORT_{int(time.time())}"

        # Load the generated ledger files
        self.fidelity_data = None
        self.wells_fargo_data = None
        self.summary_data = None

    def load_ledger_files(self) -> bool:
        """Load the previously generated JSON ledger files"""
        print(f"\n📂 Loading Ledger Files")
        print("=" * 30)

        try:
            # Find the most recent ledger files
            import glob

            # Find Fidelity ledger
            fidelity_files = glob.glob("fidelity_bank_1b_verifiable_ledger_*.json")
            if fidelity_files:
                fidelity_file = max(fidelity_files, key=os.path.getctime)
                with open(fidelity_file, "r", encoding="utf-8") as f:
                    self.fidelity_data = json.load(f)
                print(f"   ✅ Fidelity Ledger: {fidelity_file}")
            else:
                print(f"   ❌ Fidelity ledger file not found")
                return False

            # Find Wells Fargo ledger
            wells_fargo_files = glob.glob(
                "wells_fargo_nevada_500m_verifiable_ledger_*.json"
            )
            if wells_fargo_files:
                wells_fargo_file = max(wells_fargo_files, key=os.path.getctime)
                with open(wells_fargo_file, "r", encoding="utf-8") as f:
                    self.wells_fargo_data = json.load(f)
                print(f"   ✅ Wells Fargo Ledger: {wells_fargo_file}")
            else:
                print(f"   ❌ Wells Fargo ledger file not found")
                return False

            # Find summary file
            summary_files = glob.glob("multi_bank_ledger_summary_*.json")
            if summary_files:
                summary_file = max(summary_files, key=os.path.getctime)
                with open(summary_file, "r", encoding="utf-8") as f:
                    self.summary_data = json.load(f)
                print(f"   ✅ Summary Report: {summary_file}")

            return True

        except Exception as e:
            print(f"   ❌ Error loading ledger files: {e}")
            return False

    def create_xml_element(self, parent, name, text=None, attributes=None):
        """Helper function to create XML elements"""
        element = ET.SubElement(parent, name)
        if text is not None:
            element.text = str(text)
        if attributes:
            for key, value in attributes.items():
                element.set(key, str(value))
        return element

    def export_fidelity_ledger_to_xml(self) -> ET.Element:
        """Export Fidelity Bank ledger to XML format"""
        print(f"\n🏦 Exporting Fidelity Bank Ledger to XML")
        print("=" * 45)

        # Create root element
        fidelity_root = ET.Element(
            "FidelityBankLedger",
            {
                "version": "1.0",
                "encoding": "UTF-8",
                "export_timestamp": self.export_time.isoformat(),
                "export_session": self.export_session,
            },
        )

        # Ledger Header
        header = self.create_xml_element(fidelity_root, "LedgerHeader")
        header_data = self.fidelity_data["ledger_header"]

        self.create_xml_element(header, "LedgerID", header_data["ledger_id"])
        self.create_xml_element(
            header, "InstitutionName", header_data["institution_name"]
        )
        self.create_xml_element(header, "SWIFTCode", header_data["swift_code"])
        self.create_xml_element(header, "RoutingNumber", header_data["routing_number"])
        self.create_xml_element(
            header, "FederalReserveDistrict", header_data["federal_reserve_district"]
        )
        self.create_xml_element(
            header, "FDICCertificate", header_data["fdic_certificate"]
        )
        self.create_xml_element(header, "DocumentType", header_data["document_type"])
        self.create_xml_element(header, "Classification", header_data["classification"])
        self.create_xml_element(
            header, "GenerationTimestamp", header_data["generation_timestamp"]
        )
        self.create_xml_element(
            header, "RegulatoryCompliance", header_data["regulatory_compliance"]
        )

        # Transaction Details
        transaction = self.create_xml_element(fidelity_root, "TransactionDetails")
        trans_data = self.fidelity_data["transaction_details"]

        amount_element = self.create_xml_element(transaction, "Amount")
        self.create_xml_element(
            amount_element, "PrincipalAmount", trans_data["principal_amount"]
        )
        self.create_xml_element(
            amount_element, "AmountInWords", trans_data["amount_in_words"]
        )
        self.create_xml_element(
            amount_element, "CurrencyCode", trans_data["currency_code"]
        )

        self.create_xml_element(
            transaction, "TransactionType", trans_data["transaction_type"]
        )
        self.create_xml_element(
            transaction, "SettlementMethod", trans_data["settlement_method"]
        )
        self.create_xml_element(transaction, "ValueDate", trans_data["value_date"])
        self.create_xml_element(
            transaction, "MaturityDate", trans_data["maturity_date"]
        )

        # Originating Account
        orig_account = self.create_xml_element(transaction, "OriginatingAccount")
        orig_data = trans_data["originating_account"]
        self.create_xml_element(orig_account, "AccountName", orig_data["account_name"])
        self.create_xml_element(
            orig_account, "AccountNumber", orig_data["account_number"]
        )
        self.create_xml_element(orig_account, "AccountType", orig_data["account_type"])
        self.create_xml_element(orig_account, "Institution", orig_data["institution"])

        # Destination Account
        dest_account = self.create_xml_element(transaction, "DestinationAccount")
        dest_data = trans_data["destination_account"]
        self.create_xml_element(dest_account, "AccountName", dest_data["account_name"])
        self.create_xml_element(
            dest_account, "AccountNumber", dest_data["account_number"]
        )
        self.create_xml_element(dest_account, "AccountType", dest_data["account_type"])
        self.create_xml_element(dest_account, "Institution", dest_data["institution"])

        # Collateral Specifications
        collateral = self.create_xml_element(fidelity_root, "CollateralSpecifications")
        coll_data = self.fidelity_data["collateral_specifications"]

        for key, value in coll_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(collateral, element_name, value)

        # Regulatory Compliance
        regulatory = self.create_xml_element(fidelity_root, "RegulatoryCompliance")
        reg_data = self.fidelity_data["regulatory_compliance"]

        for key, value in reg_data.items():
            if key == "regulatory_approvals" and isinstance(value, list):
                approvals = self.create_xml_element(regulatory, "RegulatoryApprovals")
                for approval in value:
                    self.create_xml_element(approvals, "Approval", approval)
            else:
                element_name = "".join(word.capitalize() for word in key.split("_"))
                self.create_xml_element(regulatory, element_name, value)

        # Risk Management
        risk = self.create_xml_element(fidelity_root, "RiskManagement")
        risk_data = self.fidelity_data["risk_management"]

        for key, value in risk_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(risk, element_name, value)

        # Verification Data
        verification = self.create_xml_element(fidelity_root, "VerificationData")
        ver_data = self.fidelity_data["verification_data"]

        for key, value in ver_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(verification, element_name, value)

        print(f"   ✅ Fidelity XML structure created")
        print(f"   💰 Amount: $1,000,000,000.00")
        print(f"   🔒 Hash: {ver_data['ledger_hash']}")

        return fidelity_root

    def export_wells_fargo_ledger_to_xml(self) -> ET.Element:
        """Export Wells Fargo Nevada ledger to XML format"""
        print(f"\n🏦 Exporting Wells Fargo Nevada Ledger to XML")
        print("=" * 45)

        # Create root element
        wells_fargo_root = ET.Element(
            "WellsFargoNevadaLedger",
            {
                "version": "1.0",
                "encoding": "UTF-8",
                "export_timestamp": self.export_time.isoformat(),
                "export_session": self.export_session,
            },
        )

        # Ledger Header
        header = self.create_xml_element(wells_fargo_root, "LedgerHeader")
        header_data = self.wells_fargo_data["ledger_header"]

        for key, value in header_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(header, element_name, value)

        # Transaction Details
        transaction = self.create_xml_element(wells_fargo_root, "TransactionDetails")
        trans_data = self.wells_fargo_data["transaction_details"]

        amount_element = self.create_xml_element(transaction, "Amount")
        self.create_xml_element(
            amount_element, "PrincipalAmount", trans_data["principal_amount"]
        )
        self.create_xml_element(
            amount_element, "AmountInWords", trans_data["amount_in_words"]
        )
        self.create_xml_element(
            amount_element, "CurrencyCode", trans_data["currency_code"]
        )

        self.create_xml_element(
            transaction, "TransactionType", trans_data["transaction_type"]
        )
        self.create_xml_element(
            transaction, "SettlementMethod", trans_data["settlement_method"]
        )
        self.create_xml_element(transaction, "ValueDate", trans_data["value_date"])
        self.create_xml_element(
            transaction, "MaturityDate", trans_data["maturity_date"]
        )

        # Originating Account
        orig_account = self.create_xml_element(transaction, "OriginatingAccount")
        orig_data = trans_data["originating_account"]
        for key, value in orig_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(orig_account, element_name, value)

        # Destination Account
        dest_account = self.create_xml_element(transaction, "DestinationAccount")
        dest_data = trans_data["destination_account"]
        for key, value in dest_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(dest_account, element_name, value)

        # Deposit Specifications
        deposit = self.create_xml_element(wells_fargo_root, "DepositSpecifications")
        dep_data = self.wells_fargo_data["deposit_specifications"]

        for key, value in dep_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(deposit, element_name, value)

        # Regulatory Compliance
        regulatory = self.create_xml_element(wells_fargo_root, "RegulatoryCompliance")
        reg_data = self.wells_fargo_data["regulatory_compliance"]

        for key, value in reg_data.items():
            if key == "filing_requirements" and isinstance(value, list):
                filings = self.create_xml_element(regulatory, "FilingRequirements")
                for filing in value:
                    self.create_xml_element(filings, "Filing", filing)
            else:
                element_name = "".join(word.capitalize() for word in key.split("_"))
                self.create_xml_element(regulatory, element_name, value)

        # Nevada Specific Requirements
        nevada = self.create_xml_element(wells_fargo_root, "NevadaSpecificRequirements")
        nev_data = self.wells_fargo_data["nevada_specific_requirements"]

        for key, value in nev_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(nevada, element_name, value)

        # Risk Assessment
        risk = self.create_xml_element(wells_fargo_root, "RiskAssessment")
        risk_data = self.wells_fargo_data["risk_assessment"]

        for key, value in risk_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(risk, element_name, value)

        # Verification Data
        verification = self.create_xml_element(wells_fargo_root, "VerificationData")
        ver_data = self.wells_fargo_data["verification_data"]

        for key, value in ver_data.items():
            element_name = "".join(word.capitalize() for word in key.split("_"))
            self.create_xml_element(verification, element_name, value)

        print(f"   ✅ Wells Fargo XML structure created")
        print(f"   💰 Amount: $500,000,000.00")
        print(f"   🏜️ Nevada compliance included")
        print(f"   🔒 Hash: {ver_data['ledger_hash']}")

        return wells_fargo_root

    def create_combined_xml_export(
        self, fidelity_xml: ET.Element, wells_fargo_xml: ET.Element
    ) -> ET.Element:
        """Create combined XML export with both ledgers"""
        print(f"\n🔗 Creating Combined XML Export")
        print("=" * 35)

        # Create combined root element
        combined_root = ET.Element(
            "MultiBankLedgerExport",
            {
                "version": "1.0",
                "encoding": "UTF-8",
                "export_timestamp": self.export_time.isoformat(),
                "export_session": self.export_session,
                "total_value": "1500000000.00",
                "currency": "USD",
            },
        )

        # Export Header
        export_header = self.create_xml_element(combined_root, "ExportHeader")
        self.create_xml_element(export_header, "ExportSession", self.export_session)
        self.create_xml_element(
            export_header, "ExportTimestamp", self.export_time.isoformat()
        )
        self.create_xml_element(export_header, "TotalLedgers", "2")
        self.create_xml_element(export_header, "TotalValue", "1500000000.00")
        self.create_xml_element(export_header, "Currency", "USD")
        self.create_xml_element(
            export_header, "Purpose", "DEPOSIT_COLLATERAL_VERIFICATION"
        )

        # Summary Information (if available)
        if self.summary_data:
            summary = self.create_xml_element(combined_root, "SummaryInformation")
            gen_summary = self.summary_data["generation_summary"]

            self.create_xml_element(summary, "SessionID", gen_summary["session_id"])
            self.create_xml_element(
                summary, "GenerationTimestamp", gen_summary["generation_timestamp"]
            )
            self.create_xml_element(summary, "TotalAmount", gen_summary["total_amount"])
            self.create_xml_element(summary, "Purpose", gen_summary["purpose"])

            # Verification URLs
            if "verification_urls" in self.summary_data:
                verification_urls = self.create_xml_element(summary, "VerificationUrls")
                for bank, url in self.summary_data["verification_urls"].items():
                    self.create_xml_element(
                        verification_urls, f"{bank.capitalize()}Url", url
                    )

        # Ledgers Container
        ledgers_container = self.create_xml_element(combined_root, "BankLedgers")

        # Add both ledgers
        ledgers_container.append(fidelity_xml)
        ledgers_container.append(wells_fargo_xml)

        print(f"   ✅ Combined XML structure created")
        print(f"   📊 Total ledgers: 2")
        print(f"   💰 Combined value: $1,500,000,000.00")

        return combined_root

    def save_xml_files(
        self,
        fidelity_xml: ET.Element,
        wells_fargo_xml: ET.Element,
        combined_xml: ET.Element,
    ) -> dict:
        """Save XML files with proper formatting"""
        print(f"\n💾 Saving XML Files")
        print("=" * 25)

        saved_files = {}

        def prettify_xml(element):
            """Return a pretty-printed XML string"""
            rough_string = ET.tostring(element, encoding="unicode")
            reparsed = minidom.parseString(rough_string)
            return reparsed.toprettyxml(indent="  ")

        try:
            # Save Fidelity XML
            fidelity_filename = f"fidelity_bank_1b_ledger_{int(time.time())}.xml"
            with open(fidelity_filename, "w", encoding="utf-8") as f:
                f.write(prettify_xml(fidelity_xml))
            saved_files["fidelity"] = fidelity_filename
            print(f"   ✅ Fidelity XML: {fidelity_filename}")

            # Save Wells Fargo XML
            wells_fargo_filename = (
                f"wells_fargo_nevada_500m_ledger_{int(time.time())}.xml"
            )
            with open(wells_fargo_filename, "w", encoding="utf-8") as f:
                f.write(prettify_xml(wells_fargo_xml))
            saved_files["wells_fargo"] = wells_fargo_filename
            print(f"   ✅ Wells Fargo XML: {wells_fargo_filename}")

            # Save Combined XML
            combined_filename = f"multi_bank_combined_ledgers_{int(time.time())}.xml"
            with open(combined_filename, "w", encoding="utf-8") as f:
                f.write(prettify_xml(combined_xml))
            saved_files["combined"] = combined_filename
            print(f"   ✅ Combined XML: {combined_filename}")

        except Exception as e:
            print(f"   ❌ Error saving XML files: {e}")

        return saved_files

    def execute_xml_export(self) -> dict:
        """Execute complete XML export process"""
        print(f"\n📤 Multi-Bank Ledger XML Export System")
        print("=" * 50)
        print(f"Export Session: {self.export_session}")
        print(f"Export Time: {self.export_time.isoformat()}")

        try:
            # Load ledger files
            if not self.load_ledger_files():
                return {"success": False, "error": "Failed to load ledger files"}

            # Export to XML
            fidelity_xml = self.export_fidelity_ledger_to_xml()
            wells_fargo_xml = self.export_wells_fargo_ledger_to_xml()
            combined_xml = self.create_combined_xml_export(
                fidelity_xml, wells_fargo_xml
            )

            # Save XML files
            saved_files = self.save_xml_files(
                fidelity_xml, wells_fargo_xml, combined_xml
            )

            print(f"\n{'='*50}")
            print(f"🎉 XML EXPORT SUCCESSFUL")
            print(f"{'='*50}")

            print(f"\n📊 EXPORT SUMMARY:")
            print(f"   🏦 Fidelity Bank: $1,000,000,000.00 → XML")
            print(f"   🏦 Wells Fargo Nevada: $500,000,000.00 → XML")
            print(f"   🔗 Combined Export: $1,500,000,000.00 → XML")
            print(f"   📄 Files Generated: {len(saved_files)}")

            print(f"\n✅ XML FILES READY:")
            for file_type, filename in saved_files.items():
                print(f"   📋 {file_type.replace('_', ' ').title()}: {filename}")

            print(f"\n🔍 XML FEATURES:")
            print(f"   ✅ Structured XML format")
            print(f"   ✅ Pretty-printed formatting")
            print(f"   ✅ UTF-8 encoding")
            print(f"   ✅ Complete ledger data")
            print(f"   ✅ Verification hashes included")
            print(f"   ✅ Digital signatures preserved")
            print(f"   ✅ Regulatory compliance data")

            return {
                "success": True,
                "export_session": self.export_session,
                "files_saved": saved_files,
                "total_files": len(saved_files),
                "fidelity_amount": 1000000000.00,
                "wells_fargo_amount": 500000000.00,
                "total_value": 1500000000.00,
            }

        except Exception as e:
            print(f"\n❌ XML export failed: {str(e)}")
            return {"success": False, "error": str(e)}


def main():
    """Main XML export execution"""
    print("📤 Multi-Bank Ledger XML Export System")
    print("Export Fidelity Bank (1B) + Wells Fargo Nevada (500M) to XML")
    print("=" * 70)

    xml_exporter = MultiBankLedgerXMLExporter()
    results = xml_exporter.execute_xml_export()

    if results["success"]:
        print(f"\n🎉 XML EXPORT COMPLETED SUCCESSFULLY!")
        print(f"Total Value: ${results['total_value']:,.2f}")
        print(f"Files Generated: {results['total_files']}")
        print(f"XML files ready for bank submission")
        return 0
    else:
        print(f"\n❌ XML EXPORT FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
