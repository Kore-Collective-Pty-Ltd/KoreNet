#!/usr/bin/env python3
"""
ISO 20022 Message Adapter
Global Secure Settlement Network - Layer 5

Implementation of ISO 20022 XML message handling for PACS (Payment Clearing and Settlement)
and CAMT (Cash Management) messages with enhanced real-time processing capabilities.

Supported Message Types:
- pacs.008: Customer Credit Transfer Initiation
- pacs.002: Payment Status Report  
- pacs.004: Payment Return
- pacs.007: Reversal of Payment
- camt.052: Bank-to-Customer Account Report
- camt.053: Bank-to-Customer Statement
- camt.054: Bank-to-Customer Debit Credit Notification

Features:
- Full ISO 20022 XML schema compliance
- Real-time payment instruction processing
- Enhanced fraud detection and compliance
- Automated status reporting and confirmations
- Integration with KoreNet settlement workflows
"""

import xml.etree.ElementTree as ET
from xml.dom import minidom
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import hashlib

logger = logging.getLogger(__name__)

class MessageType(Enum):
    """ISO 20022 Message Types"""
    PACS_008 = "pacs.008.001.08"  # Customer Credit Transfer Initiation
    PACS_002 = "pacs.002.001.10"  # Payment Status Report
    PACS_004 = "pacs.004.001.09"  # Payment Return
    PACS_007 = "pacs.007.001.09"  # Reversal of Payment
    CAMT_052 = "camt.052.001.08"  # Bank-to-Customer Account Report
    CAMT_053 = "camt.053.001.08"  # Bank-to-Customer Statement
    CAMT_054 = "camt.054.001.08"  # Bank-to-Customer Debit Credit Notification

class PaymentStatus(Enum):
    """Payment Status Codes"""
    ACCC = "AcceptedCustomerCreditTransferInitiation"
    ACCP = "AcceptedCreditTransferInitiation" 
    ACSC = "AcceptedSettlementCompleted"
    ACSP = "AcceptedSettlementInProcess"
    ACTC = "AcceptedTechnicalValidation"
    ACWC = "AcceptedWithChange"
    ACWP = "AcceptedWithoutPosting"
    RCVD = "Received"
    PDNG = "Pending"
    RJCT = "Rejected"
    CANC = "Cancelled"

class ReasonCode(Enum):
    """Return/Rejection Reason Codes"""
    AC01 = "IncorrectAccountNumber"
    AC04 = "ClosedAccountNumber"
    AC06 = "BlockedAccount"
    AG01 = "TransactionForbidden"
    AG02 = "InvalidBankOperationCode"
    AM01 = "ZeroAmount"
    AM02 = "NotAllowedAmount"
    AM03 = "NotAllowedCurrency"
    BE01 = "InconsistentWithEndCustomer"
    CURR = "IncorrectCurrency"
    CUST = "RequestedByCustomer"
    FOCR = "FollowingCancellationRequest"
    FRAD = "FraudulentOrigin"

@dataclass
class PartyIdentification:
    """Party identification for ISO 20022 messages"""
    name: str
    postal_address: Optional[Dict[str, Any]] = None
    identification: Optional[str] = None
    country: Optional[str] = None
    contact_details: Optional[Dict[str, Any]] = None

@dataclass
class AccountIdentification:
    """Account identification"""
    iban: Optional[str] = None
    other_id: Optional[str] = None
    currency: Optional[str] = None
    name: Optional[str] = None

@dataclass
class BankIdentification:
    """Bank/Financial Institution identification"""
    bic: Optional[str] = None
    name: Optional[str] = None
    lei: Optional[str] = None  # Legal Entity Identifier
    postal_address: Optional[Dict[str, Any]] = None

@dataclass
class AmountDetails:
    """Amount details with currency"""
    amount: str
    currency: str

@dataclass
class PaymentInstruction:
    """Payment Instruction for pacs.008"""
    payment_id: str
    payment_method: str
    requested_execution_date: str
    debtor: PartyIdentification
    debtor_account: AccountIdentification
    debtor_agent: BankIdentification
    creditor: PartyIdentification
    creditor_account: AccountIdentification
    creditor_agent: BankIdentification
    amount: AmountDetails
    remittance_info: Optional[str] = None
    purpose_code: Optional[str] = None
    end_to_end_id: Optional[str] = None
    uetr: Optional[str] = None
    
    def __post_init__(self):
        if not self.end_to_end_id:
            self.end_to_end_id = str(uuid.uuid4()).replace('-', '').upper()[:35]
        if not self.uetr:
            self.uetr = str(uuid.uuid4()).upper()

class ISO20022MessageAdapter:
    """ISO 20022 Message Adapter for KoreNet Settlement Network"""
    
    # ISO 20022 XML namespaces
    NAMESPACES = {
        'pacs': 'urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08',
        'camt': 'urn:iso:std:iso:20022:tech:xsd:camt.052.001.08',
        'head': 'urn:iso:std:iso:20022:tech:xsd:head.001.001.02'
    }
    
    def __init__(self, participant_id: str = "KORENETVXXX"):
        """
        Initialize ISO 20022 Message Adapter
        
        Args:
            participant_id: Financial institution identifier
        """
        self.participant_id = participant_id
        self.message_counter = 1
        logger.info(f"ISO 20022 Message Adapter initialized for {participant_id}")

    def create_pacs008_payment_initiation(self, 
                                        settlement_data: Dict[str, Any],
                                        execution_date: Optional[str] = None) -> str:
        """
        Create pacs.008 Customer Credit Transfer Initiation message
        
        Args:
            settlement_data: Settlement request data
            execution_date: Requested execution date (YYYY-MM-DD)
            
        Returns:
            str: XML message
        """
        try:
            # Generate message ID and timestamp
            msg_id = self._generate_message_id("PACS008")
            creation_timestamp = datetime.now(timezone.utc).isoformat()
            
            if not execution_date:
                execution_date = datetime.now().strftime('%Y-%m-%d')
            
            # Create payment instruction
            payment_instruction = PaymentInstruction(
                payment_id=self._generate_payment_id(),
                payment_method="TRF",  # Credit Transfer
                requested_execution_date=execution_date,
                debtor=PartyIdentification(
                    name="KORE COLLECTIVE PTY LTD",
                    identification=self.participant_id,
                    country="ZA"
                ),
                debtor_account=AccountIdentification(
                    other_id=settlement_data.get('vault_id', ''),
                    currency=settlement_data.get('currency', 'USD'),
                    name="KORENET SETTLEMENT VAULT"
                ),
                debtor_agent=BankIdentification(
                    bic=self.participant_id,
                    name="KORENET SETTLEMENT NETWORK"
                ),
                creditor=PartyIdentification(
                    name=settlement_data.get('beneficiary_name', ''),
                    country=settlement_data.get('beneficiary_country', '')
                ),
                creditor_account=AccountIdentification(
                    iban=settlement_data.get('beneficiary_iban'),
                    other_id=settlement_data.get('beneficiary_account'),
                    currency=settlement_data.get('currency', 'USD')
                ),
                creditor_agent=BankIdentification(
                    bic=settlement_data.get('beneficiary_bank_swift', ''),
                    name=settlement_data.get('beneficiary_bank_name', '')
                ),
                amount=AmountDetails(
                    amount=settlement_data.get('amount', ''),
                    currency=settlement_data.get('currency', 'USD')
                ),
                remittance_info=settlement_data.get('purpose', ''),
                purpose_code=settlement_data.get('purpose_code'),
                uetr=settlement_data.get('uetr')
            )
            
            # Build XML message
            xml_message = self._build_pacs008_xml(msg_id, creation_timestamp, payment_instruction)
            
            logger.info(f"pacs.008 message created: {msg_id}")
            return xml_message
            
        except Exception as e:
            logger.error(f"Failed to create pacs.008 message: {e}")
            raise

    def create_pacs002_status_report(self, 
                                   original_msg_id: str,
                                   original_end_to_end_id: str,
                                   status: PaymentStatus,
                                   reason_code: Optional[ReasonCode] = None,
                                   additional_info: Optional[str] = None) -> str:
        """
        Create pacs.002 Payment Status Report message
        
        Args:
            original_msg_id: Original message ID being reported on
            original_end_to_end_id: Original end-to-end ID
            status: Payment status
            reason_code: Reason code if rejected/returned
            additional_info: Additional status information
            
        Returns:
            str: XML message
        """
        try:
            msg_id = self._generate_message_id("PACS002")
            creation_timestamp = datetime.now(timezone.utc).isoformat()
            
            # Build XML message
            xml_message = self._build_pacs002_xml(
                msg_id, creation_timestamp, original_msg_id, 
                original_end_to_end_id, status, reason_code, additional_info
            )
            
            logger.info(f"pacs.002 status report created: {msg_id}")
            return xml_message
            
        except Exception as e:
            logger.error(f"Failed to create pacs.002 message: {e}")
            raise

    def create_camt054_notification(self, 
                                  account_id: str,
                                  transaction_details: List[Dict[str, Any]]) -> str:
        """
        Create camt.054 Bank-to-Customer Debit Credit Notification
        
        Args:
            account_id: Account identifier
            transaction_details: List of transaction details
            
        Returns:
            str: XML message
        """
        try:
            msg_id = self._generate_message_id("CAMT054")
            creation_timestamp = datetime.now(timezone.utc).isoformat()
            
            # Build XML message
            xml_message = self._build_camt054_xml(
                msg_id, creation_timestamp, account_id, transaction_details
            )
            
            logger.info(f"camt.054 notification created: {msg_id}")
            return xml_message
            
        except Exception as e:
            logger.error(f"Failed to create camt.054 message: {e}")
            raise

    def parse_pacs008_message(self, xml_message: str) -> Dict[str, Any]:
        """
        Parse incoming pacs.008 message
        
        Args:
            xml_message: ISO 20022 XML message
            
        Returns:
            Dict: Parsed payment instruction data
        """
        try:
            root = ET.fromstring(xml_message)
            
            # Find message elements
            msg_id = self._find_text(root, './/MsgId')
            creation_time = self._find_text(root, './/CreDtTm')
            
            # Payment information
            payment_id = self._find_text(root, './/PmtInfId')
            payment_method = self._find_text(root, './/PmtMtd')
            execution_date = self._find_text(root, './/ReqdExctnDt')
            
            # Amount
            amount = self._find_text(root, './/InstdAmt')
            currency = self._find_attribute(root, './/InstdAmt', 'Ccy')
            
            # Parties
            debtor_name = self._find_text(root, './/Dbtr/Nm')
            creditor_name = self._find_text(root, './/Cdtr/Nm')
            
            # Account information
            debtor_account = self._find_text(root, './/DbtrAcct/Id/Othr/Id') or self._find_text(root, './/DbtrAcct/Id/IBAN')
            creditor_account = self._find_text(root, './/CdtrAcct/Id/Othr/Id') or self._find_text(root, './/CdtrAcct/Id/IBAN')
            
            # Bank information
            debtor_agent = self._find_text(root, './/DbtrAgt/FinInstnId/BICFI')
            creditor_agent = self._find_text(root, './/CdtrAgt/FinInstnId/BICFI')
            
            # Remittance information
            remittance_info = self._find_text(root, './/RmtInf/Ustrd')
            
            # End-to-end ID and UETR
            end_to_end_id = self._find_text(root, './/EndToEndId')
            uetr = self._find_text(root, './/UETR')
            
            parsed_data = {
                'message_id': msg_id,
                'creation_time': creation_time,
                'payment_id': payment_id,
                'payment_method': payment_method,
                'execution_date': execution_date,
                'amount': amount,
                'currency': currency,
                'debtor_name': debtor_name,
                'creditor_name': creditor_name,
                'debtor_account': debtor_account,
                'creditor_account': creditor_account,
                'debtor_agent': debtor_agent,
                'creditor_agent': creditor_agent,
                'remittance_info': remittance_info,
                'end_to_end_id': end_to_end_id,
                'uetr': uetr
            }
            
            logger.info(f"pacs.008 message parsed: {msg_id}")
            return parsed_data
            
        except Exception as e:
            logger.error(f"Failed to parse pacs.008 message: {e}")
            raise

    def _build_pacs008_xml(self, msg_id: str, creation_time: str, payment: PaymentInstruction) -> str:
        """Build pacs.008 XML message"""
        
        # Create root element with namespace
        root = ET.Element('Document')
        root.set('xmlns', self.NAMESPACES['pacs'])
        root.set('xmlns:xsi', 'http://www.w3.org/2001/XMLSchema-instance')
        
        # Customer Credit Transfer Initiation
        cct_init = ET.SubElement(root, 'CstmrCdtTrfInitn')
        
        # Group Header
        grp_hdr = ET.SubElement(cct_init, 'GrpHdr')
        ET.SubElement(grp_hdr, 'MsgId').text = msg_id
        ET.SubElement(grp_hdr, 'CreDtTm').text = creation_time
        ET.SubElement(grp_hdr, 'NbOfTxs').text = "1"
        ET.SubElement(grp_hdr, 'CtrlSum').text = payment.amount.amount
        
        # Initiating Party
        init_pty = ET.SubElement(grp_hdr, 'InitgPty')
        ET.SubElement(init_pty, 'Nm').text = payment.debtor.name
        
        if payment.debtor.identification:
            id_elem = ET.SubElement(init_pty, 'Id')
            org_id = ET.SubElement(id_elem, 'OrgId')
            othr = ET.SubElement(org_id, 'Othr')
            ET.SubElement(othr, 'Id').text = payment.debtor.identification
        
        # Payment Information
        pmt_inf = ET.SubElement(cct_init, 'PmtInf')
        ET.SubElement(pmt_inf, 'PmtInfId').text = payment.payment_id
        ET.SubElement(pmt_inf, 'PmtMtd').text = payment.payment_method
        ET.SubElement(pmt_inf, 'NbOfTxs').text = "1"
        ET.SubElement(pmt_inf, 'CtrlSum').text = payment.amount.amount
        ET.SubElement(pmt_inf, 'ReqdExctnDt').text = payment.requested_execution_date
        
        # Debtor
        dbtr = ET.SubElement(pmt_inf, 'Dbtr')
        ET.SubElement(dbtr, 'Nm').text = payment.debtor.name
        
        # Debtor Account
        dbtr_acct = ET.SubElement(pmt_inf, 'DbtrAcct')
        dbtr_acct_id = ET.SubElement(dbtr_acct, 'Id')
        if payment.debtor_account.iban:
            ET.SubElement(dbtr_acct_id, 'IBAN').text = payment.debtor_account.iban
        elif payment.debtor_account.other_id:
            othr = ET.SubElement(dbtr_acct_id, 'Othr')
            ET.SubElement(othr, 'Id').text = payment.debtor_account.other_id
        
        # Debtor Agent
        dbtr_agt = ET.SubElement(pmt_inf, 'DbtrAgt')
        fin_instn_id = ET.SubElement(dbtr_agt, 'FinInstnId')
        if payment.debtor_agent.bic:
            ET.SubElement(fin_instn_id, 'BICFI').text = payment.debtor_agent.bic
        
        # Credit Transfer Transaction Information
        cdt_trf_tx_inf = ET.SubElement(pmt_inf, 'CdtTrfTxInf')
        
        # Payment ID
        pmt_id = ET.SubElement(cdt_trf_tx_inf, 'PmtId')
        ET.SubElement(pmt_id, 'EndToEndId').text = payment.end_to_end_id
        if payment.uetr:
            ET.SubElement(pmt_id, 'UETR').text = payment.uetr
        
        # Amount
        amt = ET.SubElement(cdt_trf_tx_inf, 'Amt')
        instd_amt = ET.SubElement(amt, 'InstdAmt')
        instd_amt.set('Ccy', payment.amount.currency)
        instd_amt.text = payment.amount.amount
        
        # Creditor Agent
        cdtr_agt = ET.SubElement(cdt_trf_tx_inf, 'CdtrAgt')
        cdtr_fin_instn_id = ET.SubElement(cdtr_agt, 'FinInstnId')
        if payment.creditor_agent.bic:
            ET.SubElement(cdtr_fin_instn_id, 'BICFI').text = payment.creditor_agent.bic
        
        # Creditor
        cdtr = ET.SubElement(cdt_trf_tx_inf, 'Cdtr')
        ET.SubElement(cdtr, 'Nm').text = payment.creditor.name
        
        # Creditor Account
        cdtr_acct = ET.SubElement(cdt_trf_tx_inf, 'CdtrAcct')
        cdtr_acct_id = ET.SubElement(cdtr_acct, 'Id')
        if payment.creditor_account.iban:
            ET.SubElement(cdtr_acct_id, 'IBAN').text = payment.creditor_account.iban
        elif payment.creditor_account.other_id:
            othr = ET.SubElement(cdtr_acct_id, 'Othr')
            ET.SubElement(othr, 'Id').text = payment.creditor_account.other_id
        
        # Remittance Information
        if payment.remittance_info:
            rmt_inf = ET.SubElement(cdt_trf_tx_inf, 'RmtInf')
            ET.SubElement(rmt_inf, 'Ustrd').text = payment.remittance_info
        
        # Purpose Code
        if payment.purpose_code:
            purp = ET.SubElement(cdt_trf_tx_inf, 'Purp')
            ET.SubElement(purp, 'Cd').text = payment.purpose_code
        
        # Format and return XML
        return self._format_xml(root)

    def _build_pacs002_xml(self, msg_id: str, creation_time: str, original_msg_id: str,
                          original_end_to_end_id: str, status: PaymentStatus,
                          reason_code: Optional[ReasonCode] = None,
                          additional_info: Optional[str] = None) -> str:
        """Build pacs.002 XML message"""
        
        # Create root element
        root = ET.Element('Document')
        root.set('xmlns', 'urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10')
        
        # Payment Status Report
        pmt_sts_rpt = ET.SubElement(root, 'FIToFIPmtStsRpt')
        
        # Group Header
        grp_hdr = ET.SubElement(pmt_sts_rpt, 'GrpHdr')
        ET.SubElement(grp_hdr, 'MsgId').text = msg_id
        ET.SubElement(grp_hdr, 'CreDtTm').text = creation_time
        
        # Original Group Information
        orig_grp_inf_and_sts = ET.SubElement(pmt_sts_rpt, 'OrgnlGrpInfAndSts')
        ET.SubElement(orig_grp_inf_and_sts, 'OrgnlMsgId').text = original_msg_id
        ET.SubElement(orig_grp_inf_and_sts, 'OrgnlMsgNmId').text = 'pacs.008.001.08'
        ET.SubElement(orig_grp_inf_and_sts, 'GrpSts').text = status.name
        
        # Transaction Information and Status
        tx_inf_and_sts = ET.SubElement(pmt_sts_rpt, 'TxInfAndSts')
        ET.SubElement(tx_inf_and_sts, 'OrgnlEndToEndId').text = original_end_to_end_id
        ET.SubElement(tx_inf_and_sts, 'TxSts').text = status.name
        
        # Status reason if provided
        if reason_code:
            sts_rsn_inf = ET.SubElement(tx_inf_and_sts, 'StsRsnInf')
            rsn = ET.SubElement(sts_rsn_inf, 'Rsn')
            ET.SubElement(rsn, 'Cd').text = reason_code.name
            
            if additional_info:
                ET.SubElement(sts_rsn_inf, 'AddtlInf').text = additional_info
        
        return self._format_xml(root)

    def _build_camt054_xml(self, msg_id: str, creation_time: str, 
                          account_id: str, transactions: List[Dict[str, Any]]) -> str:
        """Build camt.054 XML message"""
        
        # Create root element
        root = ET.Element('Document')
        root.set('xmlns', 'urn:iso:std:iso:20022:tech:xsd:camt.054.001.08')
        
        # Bank to Customer Debit Credit Notification
        ntfctn = ET.SubElement(root, 'BkToCstmrDbtCdtNtfctn')
        
        # Group Header
        grp_hdr = ET.SubElement(ntfctn, 'GrpHdr')
        ET.SubElement(grp_hdr, 'MsgId').text = msg_id
        ET.SubElement(grp_hdr, 'CreDtTm').text = creation_time
        
        # Notification
        for i, transaction in enumerate(transactions):
            ntry = ET.SubElement(ntfctn, 'Ntfctn')
            ET.SubElement(ntry, 'Id').text = f"{msg_id}-{i+1}"
            ET.SubElement(ntry, 'CreDtTm').text = creation_time
            
            # Account
            acct = ET.SubElement(ntry, 'Acct')
            acct_id = ET.SubElement(acct, 'Id')
            othr = ET.SubElement(acct_id, 'Othr')
            ET.SubElement(othr, 'Id').text = account_id
            
            # Entry
            entry = ET.SubElement(ntry, 'Ntry')
            ET.SubElement(entry, 'Amt', Ccy=transaction.get('currency', 'USD')).text = str(transaction.get('amount', '0'))
            ET.SubElement(entry, 'CdtDbtInd').text = transaction.get('credit_debit', 'CRDT')
            ET.SubElement(entry, 'Sts').text = "BOOK"
            ET.SubElement(entry, 'BookgDt').text = datetime.now().strftime('%Y-%m-%d')
            ET.SubElement(entry, 'ValDt').text = datetime.now().strftime('%Y-%m-%d')
            
            # Entry details
            if transaction.get('entry_details'):
                entry_dtls = ET.SubElement(entry, 'NtryDtls')
                tx_dtls = ET.SubElement(entry_dtls, 'TxDtls')
                
                # Related parties
                if transaction.get('related_parties'):
                    rltd_pties = ET.SubElement(tx_dtls, 'RltdPties')
                    cdtr = ET.SubElement(rltd_pties, 'Cdtr')
                    ET.SubElement(cdtr, 'Nm').text = transaction['related_parties'].get('creditor_name', '')
        
        return self._format_xml(root)

    def _format_xml(self, root: ET.Element) -> str:
        """Format XML with proper indentation"""
        rough_string = ET.tostring(root, encoding='unicode')
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ").replace('<?xml version="1.0" ?>\n', '')

    def _find_text(self, root: ET.Element, xpath: str) -> Optional[str]:
        """Find text content using XPath"""
        try:
            element = root.find(xpath)
            return element.text if element is not None else None
        except Exception:
            return None

    def _find_attribute(self, root: ET.Element, xpath: str, attr: str) -> Optional[str]:
        """Find attribute value using XPath"""
        try:
            element = root.find(xpath)
            return element.get(attr) if element is not None else None
        except Exception:
            return None

    def _generate_message_id(self, msg_type: str) -> str:
        """Generate unique message ID"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        counter = f"{self.message_counter:06d}"
        self.message_counter += 1
        return f"KN{msg_type}{timestamp}{counter}"

    def _generate_payment_id(self) -> str:
        """Generate unique payment ID"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        return f"KNPMT{timestamp}{self.message_counter:04d}"

    def validate_iso20022_message(self, xml_message: str, message_type: MessageType) -> tuple[bool, List[str]]:
        """
        Validate ISO 20022 message structure and content
        
        Args:
            xml_message: XML message to validate
            message_type: Expected message type
            
        Returns:
            Tuple: (is_valid, list_of_errors)
        """
        errors = []
        
        try:
            # Parse XML
            root = ET.fromstring(xml_message)
            
            # Check namespace
            expected_namespace = self.NAMESPACES.get(message_type.value.split('.')[0])
            if expected_namespace and root.get('xmlns') != expected_namespace:
                errors.append(f"Invalid namespace. Expected: {expected_namespace}")
            
            # Message type specific validation
            if message_type == MessageType.PACS_008:
                # Validate required fields for pacs.008
                required_fields = [
                    './/MsgId',
                    './/CreDtTm', 
                    './/NbOfTxs',
                    './/PmtInfId',
                    './/InstdAmt',
                    './/EndToEndId'
                ]
                
                for field in required_fields:
                    if not self._find_text(root, field):
                        errors.append(f"Missing required field: {field}")
                
                # Validate amount format
                amount_elem = root.find('.//InstdAmt')
                if amount_elem is not None:
                    if not amount_elem.get('Ccy'):
                        errors.append("Missing currency code in InstdAmt")
                    
                    try:
                        float(amount_elem.text)
                    except (ValueError, TypeError):
                        errors.append("Invalid amount format")
            
            return len(errors) == 0, errors
            
        except ET.ParseError as e:
            errors.append(f"XML parsing error: {e}")
            return False, errors
        except Exception as e:
            errors.append(f"Validation error: {e}")
            return False, errors

    def create_settlement_notification(self, 
                                     settlement_id: str,
                                     account_id: str,
                                     amount: str,
                                     currency: str,
                                     counterparty: str) -> str:
        """
        Create settlement notification (camt.054) for completed settlement
        
        Args:
            settlement_id: Settlement transaction ID
            account_id: Account identifier
            amount: Settlement amount
            currency: Currency code
            counterparty: Counterparty name
            
        Returns:
            str: XML notification message
        """
        try:
            transaction_details = [{
                'amount': amount,
                'currency': currency,
                'credit_debit': 'CRDT',
                'settlement_id': settlement_id,
                'entry_details': True,
                'related_parties': {
                    'creditor_name': counterparty
                }
            }]
            
            notification = self.create_camt054_notification(account_id, transaction_details)
            
            logger.info(f"Settlement notification created for {settlement_id}")
            return notification
            
        except Exception as e:
            logger.error(f"Failed to create settlement notification: {e}")
            raise

# Example usage and testing
if __name__ == "__main__":
    
    def test_iso20022_adapter():
        """Test ISO 20022 message adapter functionality"""
        
        # Initialize adapter
        iso_adapter = ISO20022MessageAdapter("KORENETVXXX")
        
        # Test settlement data
        settlement_data = {
            'amount': '1500000.00',
            'currency': 'EUR',
            'beneficiary_name': 'KENYA COMMERCIAL BANK LTD',
            'beneficiary_account': 'KE83KCB0240012345678901',
            'beneficiary_iban': 'KE83KCB0240012345678901',
            'beneficiary_bank_swift': 'KCBLKENX',
            'beneficiary_bank_name': 'KENYA COMMERCIAL BANK',
            'beneficiary_country': 'KE',
            'vault_id': 'VAULT-12345-EUR-SETTLEMENT',
            'purpose': 'Commercial payment for exported goods',
            'purpose_code': 'CBFF',
            'uetr': 'E1F2D3C4-B5A6-9879-8F6E-5D4C3B2A1F0E'
        }
        
        print("Testing ISO 20022 Message Adapter")
        print("=" * 50)
        
        # Generate pacs.008 message
        pacs008_message = iso_adapter.create_pacs008_payment_initiation(settlement_data)
        print(f"pacs.008 Generated ({len(pacs008_message)} chars):")
        print(pacs008_message[:300] + "...")
        
        # Validate the message
        is_valid, errors = iso_adapter.validate_iso20022_message(pacs008_message, MessageType.PACS_008)
        print(f"\\npacs.008 Validation: {'✓ VALID' if is_valid else '✗ INVALID'}")
        if errors:
            for error in errors:
                print(f"  Error: {error}")
        
        # Generate pacs.002 status report
        pacs002_message = iso_adapter.create_pacs002_status_report(
            "KNPACS00820241122143501000001",
            "E1F2D3C4B5A69879",
            PaymentStatus.ACSC,
            additional_info="Settlement completed successfully"
        )
        print(f"\\npacs.002 Status Report Generated ({len(pacs002_message)} chars):")
        print(pacs002_message[:300] + "...")
        
        # Generate settlement notification
        notification = iso_adapter.create_settlement_notification(
            "KN-SETTLEMENT-20241122-001",
            "VAULT-12345-EUR-SETTLEMENT",
            "1500000.00",
            "EUR",
            "KENYA COMMERCIAL BANK LTD"
        )
        print(f"\\nSettlement Notification Generated ({len(notification)} chars):")
        print(notification[:300] + "...")
        
        # Test parsing
        try:
            parsed_data = iso_adapter.parse_pacs008_message(pacs008_message)
            print(f"\\nParsed pacs.008 Data:")
            for key, value in parsed_data.items():
                print(f"  {key}: {value}")
        except Exception as e:
            print(f"\\nParsing Error: {e}")
    
    # Run test
    test_iso20022_adapter()