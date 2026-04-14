#!/usr/bin/env python3
"""
ISO 20022 Validation Engine
Production-ready validation for pacs.008/pacs.009 and MT message mapping

This module provides comprehensive validation for:
- pacs.008 (Customer Credit Transfer)
- pacs.009 (Financial Institution Credit Transfer)
- MT103/MT202 message mapping
- Business rule validation
- UETR handling for gpi
"""

import json
import uuid
import hashlib
import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta, timezone
import xml.etree.ElementTree as ET
import re
from decimal import Decimal, InvalidOperation

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ValidationStatus(Enum):
    """Validation status enumeration"""
    VALID = "VALID"
    INVALID = "INVALID"
    WARNING = "WARNING"

class MessageType(Enum):
    """ISO 20022 message types"""
    PACS_008 = "pacs.008"  # Customer Credit Transfer
    PACS_009 = "pacs.009"  # Financial Institution Credit Transfer
    MT103 = "MT103"        # Customer Credit Transfer
    MT202 = "MT202"        # General Financial Institution Transfer

@dataclass
class ValidationResult:
    """Validation result data structure"""
    status: str
    message_type: str
    message_id: str
    errors: List[str]
    warnings: List[str]
    validation_details: Dict[str, Any]
    timestamp: str

@dataclass
class FieldValidation:
    """Field validation result"""
    field_path: str
    value: Any
    is_valid: bool
    error_message: Optional[str] = None
    warning_message: Optional[str] = None

class ISO20022Validator:
    """ISO 20022 message validator"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.currency_codes = self._load_currency_codes()
        self.bic_codes = self._load_bic_codes()
        self.purpose_codes = self._load_purpose_codes()
        self.validation_rules = self._load_validation_rules()
    
    def _load_currency_codes(self) -> List[str]:
        """Load valid ISO 4217 currency codes"""
        return [
            'USD', 'EUR', 'GBP', 'JPY', 'CHF', 'CAD', 'AUD', 'NZD',
            'SEK', 'NOK', 'DKK', 'PLN', 'CZK', 'HUF', 'RUB', 'CNY',
            'HKD', 'SGD', 'KRW', 'INR', 'BRL', 'MXN', 'ZAR', 'TRY',
            'AED', 'SAR', 'QAR', 'KWD', 'BHD', 'OMR', 'JOD', 'LBP',
            'EGP', 'MAD', 'TND', 'DZD', 'LYD', 'SDG', 'ETB', 'KES',
            'UGX', 'TZS', 'MWK', 'ZMW', 'BWP', 'SZL', 'LSL', 'NAD',
            'MUR', 'SCR', 'KMF', 'DJF', 'ERN', 'SOS', 'ETB', 'TND'
        ]
    
    def _load_bic_codes(self) -> List[str]:
        """Load valid BIC codes (simplified - in production, use full BIC database)"""
        return [
            'CHASUS33XXX', 'HSBCHKHHXXX', 'DEUTDEFFXXX', 'BNPAFRPPXXX',
            'BARCLB2LXXX', 'UBSWCHZHXXX', 'CRESCHZZXXX', 'KOREUS33XXX',
            'JPMORGANCHASE', 'WELLSFARGO', 'BANKOFAMERICA', 'CITIBANK'
        ]
    
    def _load_purpose_codes(self) -> List[str]:
        """Load valid purpose codes"""
        return [
            'SALA', 'BONU', 'COMM', 'DIVI', 'INTE', 'LOAN', 'PENS',
            'RENT', 'ROYA', 'SUPP', 'TAXS', 'TRAD', 'VATX', 'HEDG',
            'INTC', 'TREA', 'ACCT', 'CASH', 'CLRG', 'COLL', 'COMC',
            'CPKC', 'DEPT', 'DERI', 'ELEC', 'ESTX', 'GOVT', 'HSTI',
            'ICRF', 'IDCP', 'IHRP', 'INSU', 'INVS', 'LBRI', 'LIFI',
            'LOAR', 'OTHR', 'POPE', 'REBT', 'REFU', 'RINP', 'RPCR',
            'SDVA', 'SECU', 'SSBE', 'SUPP', 'TAXS', 'TREA', 'TRFD',
            'VATX', 'WHLD'
        ]
    
    def _load_validation_rules(self) -> Dict[str, Any]:
        """Load validation rules configuration"""
        return {
            'max_message_id_length': 35,
            'max_remittance_length': 140,
            'max_beneficiary_name_length': 70,
            'max_ordering_customer_length': 70,
            'min_amount': Decimal('0.01'),
            'max_amount': Decimal('999999999999.99'),
            'max_transactions_per_message': 1000,
            'uetr_required_for_gpi': True,
            'bic_validation_required': True,
            'iban_checksum_required': True
        }
    
    def validate_message(self, message_data: Dict[str, Any], message_type: str) -> ValidationResult:
        """Validate ISO 20022 message"""
        try:
            logger.info(f"Validating {message_type} message")
            
            # Initialize validation result
            result = ValidationResult(
                status=ValidationStatus.VALID.value,
                message_type=message_type,
                message_id="",
                errors=[],
                warnings=[],
                validation_details={},
                timestamp=datetime.now(timezone.utc).isoformat() + "Z"
            )
            
            # Extract message ID
            result.message_id = self._extract_message_id(message_data, message_type)
            
            # Perform validation based on message type
            if message_type == MessageType.PACS_008.value:
                self._validate_pacs008(message_data, result)
            elif message_type == MessageType.PACS_009.value:
                self._validate_pacs009(message_data, result)
            elif message_type == MessageType.MT103.value:
                self._validate_mt103(message_data, result)
            elif message_type == MessageType.MT202.value:
                self._validate_mt202(message_data, result)
            else:
                result.errors.append(f"Unsupported message type: {message_type}")
                result.status = ValidationStatus.INVALID.value
            
            # Determine final status
            if result.errors:
                result.status = ValidationStatus.INVALID.value
            elif result.warnings:
                result.status = ValidationStatus.WARNING.value
            
            logger.info(f"Validation completed: {result.status}")
            return result
            
        except Exception as e:
            logger.error(f"Validation failed: {str(e)}")
            return ValidationResult(
                status=ValidationStatus.INVALID.value,
                message_type=message_type,
                message_id="",
                errors=[f"Validation error: {str(e)}"],
                warnings=[],
                validation_details={},
                timestamp=datetime.now(timezone.utc).isoformat() + "Z"
            )
    
    def _extract_message_id(self, message_data: Dict[str, Any], message_type: str) -> str:
        """Extract message ID from message data"""
        try:
            if message_type in [MessageType.PACS_008.value, MessageType.PACS_009.value]:
                return message_data.get('GrpHdr', {}).get('MsgId', '')
            elif message_type in [MessageType.MT103.value, MessageType.MT202.value]:
                return message_data.get('field_20', '')
            else:
                return ''
        except Exception:
            return ''
    
    def _validate_pacs008(self, message_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate pacs.008 (Customer Credit Transfer) message"""
        try:
            # Validate Group Header
            self._validate_group_header(message_data.get('GrpHdr', {}), result)
            
            # Validate Payment Information
            pmt_inf_list = message_data.get('PmtInf', [])
            if not pmt_inf_list:
                result.errors.append("PmtInf is required")
                return
            
            for pmt_inf in pmt_inf_list:
                self._validate_payment_information(pmt_inf, result)
            
            # Validate transaction count and control sum
            self._validate_transaction_counts(message_data, result)
            
        except Exception as e:
            result.errors.append(f"pacs.008 validation error: {str(e)}")
    
    def _validate_pacs009(self, message_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate pacs.009 (Financial Institution Credit Transfer) message"""
        try:
            # Validate Group Header
            self._validate_group_header(message_data.get('GrpHdr', {}), result)
            
            # Validate Credit Transfer Transaction Information
            cdt_trf_tx_inf_list = message_data.get('CdtTrfTxInf', [])
            if not cdt_trf_tx_inf_list:
                result.errors.append("CdtTrfTxInf is required")
                return
            
            for cdt_trf_tx_inf in cdt_trf_tx_inf_list:
                self._validate_credit_transfer_tx_info(cdt_trf_tx_inf, result)
            
            # Validate transaction count and control sum
            self._validate_transaction_counts(message_data, result)
            
        except Exception as e:
            result.errors.append(f"pacs.009 validation error: {str(e)}")
    
    def _validate_mt103(self, message_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate MT103 message"""
        try:
            # Validate required fields
            required_fields = ['field_20', 'field_23B', 'field_32A', 'field_50', 'field_59']
            for field in required_fields:
                if field not in message_data or not message_data[field]:
                    result.errors.append(f"Required field {field} is missing")
            
            # Validate field 20 (Transaction Reference)
            if 'field_20' in message_data:
                self._validate_field_20(message_data['field_20'], result)
            
            # Validate field 32A (Value Date, Currency Code, Amount)
            if 'field_32A' in message_data:
                self._validate_field_32a(message_data['field_32A'], result)
            
            # Validate field 50 (Ordering Customer)
            if 'field_50' in message_data:
                self._validate_field_50(message_data['field_50'], result)
            
            # Validate field 59 (Beneficiary Customer)
            if 'field_59' in message_data:
                self._validate_field_59(message_data['field_59'], result)
            
            # Validate UETR if present
            if 'field_121' in message_data:
                self._validate_uetr(message_data['field_121'], result)
            
        except Exception as e:
            result.errors.append(f"MT103 validation error: {str(e)}")
    
    def _validate_mt202(self, message_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate MT202 message"""
        try:
            # Validate required fields
            required_fields = ['field_20', 'field_21', 'field_32A', 'field_56A', 'field_57A', 'field_58A']
            for field in required_fields:
                if field not in message_data or not message_data[field]:
                    result.errors.append(f"Required field {field} is missing")
            
            # Validate field 32A (Value Date, Currency Code, Amount)
            if 'field_32A' in message_data:
                self._validate_field_32a(message_data['field_32A'], result)
            
            # Validate routing fields
            if 'field_56A' in message_data:
                self._validate_routing_field(message_data['field_56A'], 'field_56A', result)
            
            if 'field_57A' in message_data:
                self._validate_routing_field(message_data['field_57A'], 'field_57A', result)
            
            if 'field_58A' in message_data:
                self._validate_routing_field(message_data['field_58A'], 'field_58A', result)
            
        except Exception as e:
            result.errors.append(f"MT202 validation error: {str(e)}")
    
    def _validate_group_header(self, grp_hdr: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Group Header"""
        try:
            # Validate MsgId
            msg_id = grp_hdr.get('MsgId', '')
            if not msg_id:
                result.errors.append("GrpHdr.MsgId is required")
            elif len(msg_id) > self.validation_rules['max_message_id_length']:
                result.errors.append(f"GrpHdr.MsgId exceeds maximum length of {self.validation_rules['max_message_id_length']}")
            
            # Validate CreDtTm
            cre_dt_tm = grp_hdr.get('CreDtTm', '')
            if not cre_dt_tm:
                result.errors.append("GrpHdr.CreDtTm is required")
            else:
                self._validate_iso8601_datetime(cre_dt_tm, result)
            
            # Validate NbOfTxs
            nb_of_txs = grp_hdr.get('NbOfTxs', 0)
            if nb_of_txs <= 0:
                result.errors.append("GrpHdr.NbOfTxs must be greater than 0")
            elif nb_of_txs > self.validation_rules['max_transactions_per_message']:
                result.errors.append(f"GrpHdr.NbOfTxs exceeds maximum of {self.validation_rules['max_transactions_per_message']}")
            
            # Validate CtrlSum
            ctrl_sum = grp_hdr.get('CtrlSum', 0)
            if ctrl_sum <= 0:
                result.errors.append("GrpHdr.CtrlSum must be greater than 0")
            
        except Exception as e:
            result.errors.append(f"Group header validation error: {str(e)}")
    
    def _validate_payment_information(self, pmt_inf: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Payment Information"""
        try:
            # Validate PmtInfId
            pmt_inf_id = pmt_inf.get('PmtInfId', '')
            if not pmt_inf_id:
                result.errors.append("PmtInf.PmtInfId is required")
            
            # Validate PmtMtd
            pmt_mtd = pmt_inf.get('PmtMtd', '')
            if not pmt_mtd:
                result.errors.append("PmtInf.PmtMtd is required")
            elif pmt_mtd not in ['TRF', 'TRA', 'CHK', 'DDT', 'CBP', 'CHK']:
                result.warnings.append(f"Unusual payment method: {pmt_mtd}")
            
            # Validate ReqdExctnDt
            reqd_exctn_dt = pmt_inf.get('ReqdExctnDt', '')
            if not reqd_exctn_dt:
                result.errors.append("PmtInf.ReqdExctnDt is required")
            else:
                self._validate_iso8601_date(reqd_exctn_dt, result)
            
            # Validate Credit Transfer Transaction Information
            cdt_trf_tx_inf_list = pmt_inf.get('CdtTrfTxInf', [])
            for cdt_trf_tx_inf in cdt_trf_tx_inf_list:
                self._validate_credit_transfer_tx_info(cdt_trf_tx_inf, result)
            
        except Exception as e:
            result.errors.append(f"Payment information validation error: {str(e)}")
    
    def _validate_credit_transfer_tx_info(self, cdt_trf_tx_inf: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Credit Transfer Transaction Information"""
        try:
            # Validate Payment ID
            pmt_id = cdt_trf_tx_inf.get('PmtId', {})
            if not pmt_id:
                result.errors.append("CdtTrfTxInf.PmtId is required")
            else:
                self._validate_payment_id(pmt_id, result)
            
            # Validate Amount
            amt = cdt_trf_tx_inf.get('Amt', {})
            if not amt:
                result.errors.append("CdtTrfTxInf.Amt is required")
            else:
                self._validate_amount(amt, result)
            
            # Validate Creditor
            cdtr = cdt_trf_tx_inf.get('Cdtr', {})
            if not cdtr:
                result.errors.append("CdtTrfTxInf.Cdtr is required")
            else:
                self._validate_creditor(cdtr, result)
            
            # Validate Creditor Account
            cdtr_acct = cdt_trf_tx_inf.get('CdtrAcct', {})
            if not cdtr_acct:
                result.errors.append("CdtTrfTxInf.CdtrAcct is required")
            else:
                self._validate_creditor_account(cdtr_acct, result)
            
            # Validate Debtor (optional for some message types)
            dbtr = cdt_trf_tx_inf.get('Dbtr', {})
            if dbtr:
                self._validate_debtor(dbtr, result)
            
            # Validate Debtor Account (optional for some message types)
            dbtr_acct = cdt_trf_tx_inf.get('DbtrAcct', {})
            if dbtr_acct:
                self._validate_debtor_account(dbtr_acct, result)
            
            # Validate Remittance Information
            rmt_inf = cdt_trf_tx_inf.get('RmtInf', {})
            if rmt_inf:
                self._validate_remittance_information(rmt_inf, result)
            
        except Exception as e:
            result.errors.append(f"Credit transfer transaction info validation error: {str(e)}")
    
    def _validate_payment_id(self, pmt_id: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Payment ID"""
        try:
            # Validate EndToEndId (UETR for gpi)
            end_to_end_id = pmt_id.get('EndToEndId', '')
            if not end_to_end_id:
                if self.validation_rules['uetr_required_for_gpi']:
                    result.warnings.append("EndToEndId (UETR) is missing - required for gpi tracking")
            else:
                self._validate_uetr(end_to_end_id, result)
            
            # Validate InstrId (optional)
            instr_id = pmt_id.get('InstrId', '')
            if instr_id and len(instr_id) > 35:
                result.errors.append("PmtId.InstrId exceeds maximum length of 35")
            
        except Exception as e:
            result.errors.append(f"Payment ID validation error: {str(e)}")
    
    def _validate_amount(self, amt: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Amount"""
        try:
            # Validate InstdAmt
            instd_amt = amt.get('InstdAmt', {})
            if not instd_amt:
                result.errors.append("Amt.InstdAmt is required")
            else:
                amount_value = instd_amt.get('_', '')
                currency = instd_amt.get('Ccy', '')
                
                if not amount_value:
                    result.errors.append("Amt.InstdAmt value is required")
                else:
                    try:
                        amount_decimal = Decimal(amount_value)
                        if amount_decimal < self.validation_rules['min_amount']:
                            result.errors.append(f"Amount {amount_value} is below minimum {self.validation_rules['min_amount']}")
                        elif amount_decimal > self.validation_rules['max_amount']:
                            result.errors.append(f"Amount {amount_value} exceeds maximum {self.validation_rules['max_amount']}")
                    except InvalidOperation:
                        result.errors.append(f"Invalid amount format: {amount_value}")
                
                if not currency:
                    result.errors.append("Amt.InstdAmt.Ccy is required")
                elif currency not in self.currency_codes:
                    result.errors.append(f"Invalid currency code: {currency}")
            
        except Exception as e:
            result.errors.append(f"Amount validation error: {str(e)}")
    
    def _validate_creditor(self, cdtr: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Creditor"""
        try:
            # Validate Name
            name = cdtr.get('Nm', '')
            if not name:
                result.errors.append("Cdtr.Nm is required")
            elif len(name) > self.validation_rules['max_beneficiary_name_length']:
                result.errors.append(f"Cdtr.Nm exceeds maximum length of {self.validation_rules['max_beneficiary_name_length']}")
            
            # Validate Postal Address (optional)
            pstl_adr = cdtr.get('PstlAdr', {})
            if pstl_adr:
                self._validate_postal_address(pstl_adr, result)
            
        except Exception as e:
            result.errors.append(f"Creditor validation error: {str(e)}")
    
    def _validate_creditor_account(self, cdtr_acct: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Creditor Account"""
        try:
            # Validate IBAN
            iban = cdtr_acct.get('Id', {}).get('IBAN', '')
            if iban:
                self._validate_iban(iban, result)
            
            # Validate Other account identification
            othr = cdtr_acct.get('Id', {}).get('Othr', {})
            if othr and not iban:
                # Validate other account ID format
                other_id = othr.get('Id', '')
                if not other_id:
                    result.errors.append("CdtrAcct.Id.Othr.Id is required when IBAN is not provided")
            
        except Exception as e:
            result.errors.append(f"Creditor account validation error: {str(e)}")
    
    def _validate_debtor(self, dbtr: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Debtor"""
        try:
            # Validate Name
            name = dbtr.get('Nm', '')
            if not name:
                result.errors.append("Dbtr.Nm is required")
            elif len(name) > self.validation_rules['max_ordering_customer_length']:
                result.errors.append(f"Dbtr.Nm exceeds maximum length of {self.validation_rules['max_ordering_customer_length']}")
            
        except Exception as e:
            result.errors.append(f"Debtor validation error: {str(e)}")
    
    def _validate_debtor_account(self, dbtr_acct: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Debtor Account"""
        try:
            # Validate IBAN
            iban = dbtr_acct.get('Id', {}).get('IBAN', '')
            if iban:
                self._validate_iban(iban, result)
            
        except Exception as e:
            result.errors.append(f"Debtor account validation error: {str(e)}")
    
    def _validate_remittance_information(self, rmt_inf: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Remittance Information"""
        try:
            # Validate Unstructured
            ustrd = rmt_inf.get('Ustrd', '')
            if ustrd and len(ustrd) > self.validation_rules['max_remittance_length']:
                result.errors.append(f"RmtInf.Ustrd exceeds maximum length of {self.validation_rules['max_remittance_length']}")
            
            # Validate Structured
            strd = rmt_inf.get('Strd', {})
            if strd:
                self._validate_structured_remittance(strd, result)
            
        except Exception as e:
            result.errors.append(f"Remittance information validation error: {str(e)}")
    
    def _validate_structured_remittance(self, strd: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Structured Remittance Information"""
        try:
            # Validate Purpose
            purp = strd.get('Purp', {})
            if purp:
                purpose_code = purp.get('Cd', '')
                if purpose_code and purpose_code not in self.purpose_codes:
                    result.warnings.append(f"Unknown purpose code: {purpose_code}")
            
        except Exception as e:
            result.errors.append(f"Structured remittance validation error: {str(e)}")
    
    def _validate_postal_address(self, pstl_adr: Dict[str, Any], result: ValidationResult) -> None:
        """Validate Postal Address"""
        try:
            # Basic validation - in production, this would be more comprehensive
            country = pstl_adr.get('Ctry', '')
            if country and len(country) != 2:
                result.errors.append("PstlAdr.Ctry must be a 2-character country code")
            
        except Exception as e:
            result.errors.append(f"Postal address validation error: {str(e)}")
    
    def _validate_iban(self, iban: str, result: ValidationResult) -> None:
        """Validate IBAN format and checksum"""
        try:
            if not iban:
                result.errors.append("IBAN is required")
                return
            
            # Remove spaces and convert to uppercase
            iban = iban.replace(' ', '').upper()
            
            # Check length (minimum 15, maximum 34)
            if len(iban) < 15 or len(iban) > 34:
                result.errors.append(f"IBAN length {len(iban)} is invalid (must be 15-34 characters)")
                return
            
            # Check format (2 letters + 2 digits + alphanumeric)
            if not re.match(r'^[A-Z]{2}[0-9]{2}[A-Z0-9]+$', iban):
                result.errors.append("IBAN format is invalid")
                return
            
            # Validate checksum if required
            if self.validation_rules['iban_checksum_required']:
                if not self._validate_iban_checksum(iban):
                    result.errors.append("IBAN checksum is invalid")
            
        except Exception as e:
            result.errors.append(f"IBAN validation error: {str(e)}")
    
    def _validate_iban_checksum(self, iban: str) -> bool:
        """Validate IBAN checksum using mod-97 algorithm"""
        try:
            # Move first 4 characters to end
            rearranged = iban[4:] + iban[:4]
            
            # Replace letters with numbers (A=10, B=11, ..., Z=35)
            numeric = ''
            for char in rearranged:
                if char.isalpha():
                    numeric += str(ord(char) - ord('A') + 10)
                else:
                    numeric += char
            
            # Calculate mod 97
            remainder = int(numeric) % 97
            
            return remainder == 1
            
        except Exception:
            return False
    
    def _validate_uetr(self, uetr: str, result: ValidationResult) -> None:
        """Validate UETR (Unique End-to-end Transaction Reference)"""
        try:
            if not uetr:
                result.errors.append("UETR is required")
                return
            
            # UETR should be a valid UUID
            try:
                uuid.UUID(uetr)
            except ValueError:
                result.errors.append(f"Invalid UETR format: {uetr}")
            
        except Exception as e:
            result.errors.append(f"UETR validation error: {str(e)}")
    
    def _validate_field_20(self, field_20: str, result: ValidationResult) -> None:
        """Validate MT field 20 (Transaction Reference)"""
        try:
            if not field_20:
                result.errors.append("Field 20 (Transaction Reference) is required")
            elif len(field_20) > 16:
                result.errors.append("Field 20 exceeds maximum length of 16")
            
        except Exception as e:
            result.errors.append(f"Field 20 validation error: {str(e)}")
    
    def _validate_field_32a(self, field_32a: str, result: ValidationResult) -> None:
        """Validate MT field 32A (Value Date, Currency Code, Amount)"""
        try:
            if not field_32a:
                result.errors.append("Field 32A is required")
                return
            
            # Parse field 32A format: YYMMDDCCCNNNNNNNNNN
            if len(field_32a) < 11:
                result.errors.append("Field 32A format is invalid")
                return
            
            # Extract components
            value_date = field_32a[:6]  # YYMMDD
            currency = field_32a[6:9]   # CCC
            amount = field_32a[9:]      # NNNNNNNNNN
            
            # Validate currency
            if currency not in self.currency_codes:
                result.errors.append(f"Invalid currency code in field 32A: {currency}")
            
            # Validate amount
            try:
                amount_decimal = Decimal(amount) / 100  # Assuming 2 decimal places
                if amount_decimal < self.validation_rules['min_amount']:
                    result.errors.append(f"Amount in field 32A is below minimum")
                elif amount_decimal > self.validation_rules['max_amount']:
                    result.errors.append(f"Amount in field 32A exceeds maximum")
            except InvalidOperation:
                result.errors.append("Invalid amount format in field 32A")
            
        except Exception as e:
            result.errors.append(f"Field 32A validation error: {str(e)}")
    
    def _validate_field_50(self, field_50: str, result: ValidationResult) -> None:
        """Validate MT field 50 (Ordering Customer)"""
        try:
            if not field_50:
                result.errors.append("Field 50 (Ordering Customer) is required")
            elif len(field_50) > 35:
                result.errors.append("Field 50 exceeds maximum length of 35")
            
        except Exception as e:
            result.errors.append(f"Field 50 validation error: {str(e)}")
    
    def _validate_field_59(self, field_59: str, result: ValidationResult) -> None:
        """Validate MT field 59 (Beneficiary Customer)"""
        try:
            if not field_59:
                result.errors.append("Field 59 (Beneficiary Customer) is required")
            elif len(field_59) > 35:
                result.errors.append("Field 59 exceeds maximum length of 35")
            
        except Exception as e:
            result.errors.append(f"Field 59 validation error: {str(e)}")
    
    def _validate_routing_field(self, field_value: str, field_name: str, result: ValidationResult) -> None:
        """Validate MT routing fields (56A, 57A, 58A)"""
        try:
            if not field_value:
                result.errors.append(f"{field_name} is required")
                return
            
            # Extract BIC from field (format: /BIC or BIC)
            bic = field_value
            if bic.startswith('/'):
                bic = bic[1:]
            
            # Validate BIC format
            if len(bic) != 11:
                result.errors.append(f"{field_name} BIC length is invalid")
            elif not re.match(r'^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}[A-Z0-9]{3}$', bic):
                result.errors.append(f"{field_name} BIC format is invalid")
            
        except Exception as e:
            result.errors.append(f"{field_name} validation error: {str(e)}")
    
    def _validate_iso8601_datetime(self, datetime_str: str, result: ValidationResult) -> None:
        """Validate ISO 8601 datetime format"""
        try:
            datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
        except ValueError:
            result.errors.append(f"Invalid ISO 8601 datetime format: {datetime_str}")
    
    def _validate_iso8601_date(self, date_str: str, result: ValidationResult) -> None:
        """Validate ISO 8601 date format"""
        try:
            datetime.fromisoformat(date_str)
        except ValueError:
            result.errors.append(f"Invalid ISO 8601 date format: {date_str}")
    
    def _validate_transaction_counts(self, message_data: Dict[str, Any], result: ValidationResult) -> None:
        """Validate transaction counts and control sum"""
        try:
            grp_hdr = message_data.get('GrpHdr', {})
            nb_of_txs = grp_hdr.get('NbOfTxs', 0)
            ctrl_sum = grp_hdr.get('CtrlSum', 0)
            
            # Count actual transactions
            actual_count = 0
            actual_sum = Decimal('0')
            
            # Count transactions in PmtInf
            pmt_inf_list = message_data.get('PmtInf', [])
            for pmt_inf in pmt_inf_list:
                cdt_trf_tx_inf_list = pmt_inf.get('CdtTrfTxInf', [])
                actual_count += len(cdt_trf_tx_inf_list)
                
                for cdt_trf_tx_inf in cdt_trf_tx_inf_list:
                    amt = cdt_trf_tx_inf.get('Amt', {}).get('InstdAmt', {})
                    if amt and '_' in amt:
                        try:
                            actual_sum += Decimal(amt['_'])
                        except InvalidOperation:
                            pass
            
            # Validate count
            if actual_count != nb_of_txs:
                result.errors.append(f"Transaction count mismatch: header={nb_of_txs}, actual={actual_count}")
            
            # Validate control sum
            if actual_sum != Decimal(str(ctrl_sum)):
                result.errors.append(f"Control sum mismatch: header={ctrl_sum}, actual={actual_sum}")
            
        except Exception as e:
            result.errors.append(f"Transaction count validation error: {str(e)}")

# Example usage and testing
if __name__ == "__main__":
    # Configuration
    config = {
        'validation_rules': {
            'max_message_id_length': 35,
            'max_remittance_length': 140,
            'max_beneficiary_name_length': 70,
            'max_ordering_customer_length': 70,
            'min_amount': 0.01,
            'max_amount': 999999999999.99,
            'max_transactions_per_message': 1000,
            'uetr_required_for_gpi': True,
            'bic_validation_required': True,
            'iban_checksum_required': True
        }
    }
    
    # Initialize validator
    validator = ISO20022Validator(config)
    
    # Example pacs.008 message
    pacs008_message = {
        "GrpHdr": {
            "MsgId": "MSG001",
            "CreDtTm": "2025-01-19T12:00:00Z",
            "NbOfTxs": 1,
            "CtrlSum": 1000.00
        },
        "PmtInf": [{
            "PmtInfId": "PMT001",
            "PmtMtd": "TRF",
            "ReqdExctnDt": "2025-01-19",
            "CdtTrfTxInf": [{
                "PmtId": {
                    "EndToEndId": "550e8400-e29b-41d4-a716-446655440000"
                },
                "Amt": {
                    "InstdAmt": {
                        "_": "1000.00",
                        "Ccy": "USD"
                    }
                },
                "Cdtr": {
                    "Nm": "HSBC Hong Kong"
                },
                "CdtrAcct": {
                    "Id": {
                        "IBAN": "GB29NWBK60161331926819"
                    }
                },
                "Dbtr": {
                    "Nm": "KoreVault Treasury"
                },
                "RmtInf": {
                    "Ustrd": "International Trade Settlement"
                }
            }]
        }]
    }
    
    # Validate message
    result = validator.validate_message(pacs008_message, "pacs.008")
    
    print(f"Validation Status: {result.status}")
    print(f"Message ID: {result.message_id}")
    print(f"Errors: {result.errors}")
    print(f"Warnings: {result.warnings}")
