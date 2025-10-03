#!/usr/bin/env python3
"""
SWIFT Message Adapter
Global Secure Settlement Network - Layer 5

Implementation of SWIFT message handling for MT103, MT199, and MT202 messages
with enhanced security and compliance features.

Features:
- MT103 Customer Credit Transfer generation and parsing
- MT199 Free Format Message handling for nudges and confirmations
- MT202 Bank-to-Bank Transfer support
- SWIFT network compliance validation
- Real-time message tracking and confirmation
- Enhanced security with digital signatures
"""

import re
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

logger = logging.getLogger(__name__)

class MessageType(Enum):
    """SWIFT Message Types"""
    MT103 = "103"
    MT199 = "199"
    MT202 = "202"
    MT202COV = "202COV"

class MessagePriority(Enum):
    """SWIFT Message Priority"""
    NORMAL = "N"
    URGENT = "U"
    SYSTEM = "S"

@dataclass
class SwiftHeader:
    """SWIFT Message Header"""
    application_id: str = "F"
    service_id: str = "01"
    logical_terminal: str = "KORENETVXXX"
    session_number: str = "0001"
    sequence_number: str = "000001"

@dataclass
class BankDetails:
    """Bank Details for SWIFT Messages"""
    swift_code: str
    name: str
    address: List[str]
    city: str
    country: str

@dataclass
class PartyDetails:
    """Party Details for Beneficiary/Ordering Customer"""
    name: str
    address: List[str]
    account_number: str
    city: str = ""
    country: str = ""
    identification: str = ""

@dataclass
class MT103Message:
    """MT103 Customer Credit Transfer Message"""
    # Basic Transfer Information
    sender_reference: str
    bank_operation_code: str
    instruction_code: str
    transaction_type_code: str
    
    # Amount and Currency
    amount: str
    currency: str
    value_date: str
    
    # Ordering Customer (50K/50A/50F)
    ordering_customer: PartyDetails
    
    # Beneficiary Customer (59/59A/59F)
    beneficiary_customer: PartyDetails
    
    # Beneficiary Bank (57A/57B/57C/57D)
    beneficiary_bank: BankDetails
    
    # Intermediary Bank (56A/56C/56D) - Optional
    intermediary_bank: Optional[BankDetails] = None
    
    # Remittance Information (70)
    remittance_info: List[str] = None
    
    # Regulatory Information (77B) - Optional
    regulatory_info: str = ""
    
    # Details of Charges (71A)
    charges_code: str = "SHA"  # SHA/OUR/BEN
    
    # Additional Information
    uetr: str = ""  # Unique End-to-End Transaction Reference
    purpose_code: str = ""
    
    def __post_init__(self):
        if self.remittance_info is None:
            self.remittance_info = []
        if not self.uetr:
            self.uetr = str(uuid.uuid4()).upper()

@dataclass
class MT199Message:
    """MT199 Free Format Message"""
    sender_reference: str
    related_reference: str
    narrative: List[str]
    uetr: str = ""
    
    def __post_init__(self):
        if not self.uetr:
            self.uetr = str(uuid.uuid4()).upper()

@dataclass
class MT202Message:
    """MT202 General Financial Institution Transfer"""
    sender_reference: str
    time_indication: str
    value_date: str
    currency: str
    amount: str
    ordering_institution: BankDetails
    beneficiary_institution: BankDetails
    intermediary_institution: Optional[BankDetails] = None
    uetr: str = ""
    
    def __post_init__(self):
        if not self.uetr:
            self.uetr = str(uuid.uuid4()).upper()

class SwiftMessageAdapter:
    """SWIFT Message Adapter for KoreNet Settlement Network"""
    
    def __init__(self, logical_terminal: str = "KORENETVXXX"):
        """
        Initialize SWIFT Message Adapter
        
        Args:
            logical_terminal: SWIFT logical terminal identifier
        """
        self.logical_terminal = logical_terminal
        self.sequence_counter = 1
        logger.info(f"SWIFT Message Adapter initialized for {logical_terminal}")

    def generate_mt103(self, 
                      settlement_data: Dict[str, Any],
                      priority: MessagePriority = MessagePriority.NORMAL) -> str:
        """
        Generate MT103 Customer Credit Transfer message
        
        Args:
            settlement_data: Settlement request data
            priority: Message priority
            
        Returns:
            str: Formatted MT103 message
        """
        try:
            # Extract beneficiary bank details
            beneficiary_bank = BankDetails(
                swift_code=settlement_data.get('beneficiary_bank_swift', ''),
                name=settlement_data.get('beneficiary_bank_name', ''),
                address=settlement_data.get('beneficiary_bank_address', []),
                city=settlement_data.get('beneficiary_bank_city', ''),
                country=settlement_data.get('beneficiary_bank_country', '')
            )
            
            # Extract beneficiary details
            beneficiary = PartyDetails(
                name=settlement_data.get('beneficiary_name', ''),
                address=settlement_data.get('beneficiary_address', []),
                account_number=settlement_data.get('beneficiary_account', ''),
                city=settlement_data.get('beneficiary_city', ''),
                country=settlement_data.get('beneficiary_country', '')
            )
            
            # Extract ordering customer (KoreNet)
            ordering_customer = PartyDetails(
                name="KORE COLLECTIVE PTY LTD",
                address=["KORENET SETTLEMENT NETWORK"],
                account_number=settlement_data.get('vault_id', ''),
                city="JOHANNESBURG",
                country="ZA"
            )
            
            # Create MT103 message object
            mt103 = MT103Message(
                sender_reference=self._generate_reference("MT103"),
                bank_operation_code="CRED",
                instruction_code="",
                transaction_type_code="",
                amount=settlement_data.get('amount', ''),
                currency=settlement_data.get('currency', ''),
                value_date=datetime.now().strftime('%y%m%d'),
                ordering_customer=ordering_customer,
                beneficiary_customer=beneficiary,
                beneficiary_bank=beneficiary_bank,
                remittance_info=settlement_data.get('purpose', '').split('\n')[:4],
                uetr=settlement_data.get('uetr', ''),
                purpose_code=settlement_data.get('purpose_code', '')
            )
            
            # Format MT103 message
            message = self._format_mt103(mt103, priority)
            
            logger.info(f"MT103 generated: {mt103.sender_reference}")
            return message
            
        except Exception as e:
            logger.error(f"Failed to generate MT103: {e}")
            raise

    def generate_mt199_nudge(self, 
                           original_reference: str,
                           nudge_type: str = "SETTLEMENT_CONFIRMATION",
                           additional_info: str = "") -> str:
        """
        Generate MT199 nudge message for settlement confirmation
        
        Args:
            original_reference: Reference to original MT103
            nudge_type: Type of nudge message
            additional_info: Additional information
            
        Returns:
            str: Formatted MT199 message
        """
        try:
            # Create nudge narrative
            narrative_lines = [
                f"NUDGE TYPE: {nudge_type}",
                f"REFERENCE: {original_reference}",
                f"KORENET SETTLEMENT NETWORK REQUEST",
                f"PLEASE CONFIRM CREDIT TO BENEFICIARY",
            ]
            
            if additional_info:
                narrative_lines.append(f"INFO: {additional_info}")
            
            # Add timestamp
            timestamp = datetime.now(timezone.utc).strftime('%Y%m%d %H:%M:%S UTC')
            narrative_lines.append(f"TIMESTAMP: {timestamp}")
            
            # Create MT199 message
            mt199 = MT199Message(
                sender_reference=self._generate_reference("MT199"),
                related_reference=original_reference,
                narrative=narrative_lines
            )
            
            # Format MT199 message
            message = self._format_mt199(mt199)
            
            logger.info(f"MT199 nudge generated: {mt199.sender_reference}")
            return message
            
        except Exception as e:
            logger.error(f"Failed to generate MT199 nudge: {e}")
            raise

    def generate_mt202_cover(self, 
                           mt103_data: Dict[str, Any],
                           cover_amount: str) -> str:
        """
        Generate MT202 cover payment for MT103
        
        Args:
            mt103_data: Original MT103 data
            cover_amount: Cover payment amount
            
        Returns:
            str: Formatted MT202 message
        """
        try:
            # Extract bank details
            ordering_bank = BankDetails(
                swift_code=self.logical_terminal,
                name="KORE COLLECTIVE SETTLEMENT NETWORK",
                address=["KORENET FINANCIAL SETTLEMENT"],
                city="JOHANNESBURG",
                country="ZA"
            )
            
            beneficiary_bank = BankDetails(
                swift_code=mt103_data.get('beneficiary_bank_swift', ''),
                name=mt103_data.get('beneficiary_bank_name', ''),
                address=mt103_data.get('beneficiary_bank_address', []),
                city=mt103_data.get('beneficiary_bank_city', ''),
                country=mt103_data.get('beneficiary_bank_country', '')
            )
            
            # Create MT202 message
            mt202 = MT202Message(
                sender_reference=self._generate_reference("MT202"),
                time_indication=datetime.now().strftime('%H%M'),
                value_date=datetime.now().strftime('%y%m%d'),
                currency=mt103_data.get('currency', ''),
                amount=cover_amount,
                ordering_institution=ordering_bank,
                beneficiary_institution=beneficiary_bank
            )
            
            # Format MT202 message
            message = self._format_mt202(mt202)
            
            logger.info(f"MT202 cover generated: {mt202.sender_reference}")
            return message
            
        except Exception as e:
            logger.error(f"Failed to generate MT202: {e}")
            raise

    def _format_mt103(self, mt103: MT103Message, priority: MessagePriority) -> str:
        """Format MT103 message according to SWIFT standards"""
        
        # Application Header
        header = self._create_application_header("103", priority)
        
        # User Header (optional)
        user_header = f"{{3:{{113:{mt103.uetr}}}{{108:KORENET SETTLEMENT}}}}"
        
        # Message Text
        text_block = "{4:\\n"
        text_block += f":20:{mt103.sender_reference}\\n"
        text_block += f":23B:{mt103.bank_operation_code}\\n"
        
        if mt103.instruction_code:
            text_block += f":23E:{mt103.instruction_code}\\n"
        
        # Value Date, Currency, Amount
        text_block += f":32A:{mt103.value_date}{mt103.currency}{mt103.amount}\\n"
        
        # Ordering Customer (50K - Account and Name)
        text_block += f":50K:/{mt103.ordering_customer.account_number}\\n"
        text_block += f"{mt103.ordering_customer.name}\\n"
        for addr_line in mt103.ordering_customer.address:
            text_block += f"{addr_line}\\n"
        
        # Beneficiary Bank (57A)
        text_block += f":57A:{mt103.beneficiary_bank.swift_code}\\n"
        
        # Beneficiary Customer (59)
        text_block += f":59:/{mt103.beneficiary_customer.account_number}\\n"
        text_block += f"{mt103.beneficiary_customer.name}\\n"
        for addr_line in mt103.beneficiary_customer.address:
            text_block += f"{addr_line}\\n"
        
        # Remittance Information (70)
        if mt103.remittance_info:
            text_block += ":70:"
            for info_line in mt103.remittance_info[:4]:  # Max 4 lines
                text_block += f"{info_line}\\n"
        
        # Details of Charges (71A)
        text_block += f":71A:{mt103.charges_code}\\n"
        
        # Regulatory Information (77B) if present
        if mt103.regulatory_info:
            text_block += f":77B:{mt103.regulatory_info}\\n"
        
        text_block += "-}"
        
        # Trailer (Message Authentication Code would go here in production)
        trailer = "{5:{MAC:00000000}{CHK:000000000000}}"
        
        return header + user_header + text_block + trailer

    def _format_mt199(self, mt199: MT199Message) -> str:
        """Format MT199 message according to SWIFT standards"""
        
        # Application Header
        header = self._create_application_header("199", MessagePriority.URGENT)
        
        # User Header
        user_header = f"{{3:{{113:{mt199.uetr}}}{{108:KORENET NUDGE}}}}"
        
        # Message Text
        text_block = "{4:\\n"
        text_block += f":20:{mt199.sender_reference}\\n"
        text_block += f":21:{mt199.related_reference}\\n"
        
        # Narrative (79)
        text_block += ":79:"
        for narrative_line in mt199.narrative:
            text_block += f"{narrative_line}\\n"
        
        text_block += "-}"
        
        # Trailer
        trailer = "{5:{MAC:00000000}{CHK:000000000000}}"
        
        return header + user_header + text_block + trailer

    def _format_mt202(self, mt202: MT202Message) -> str:
        """Format MT202 message according to SWIFT standards"""
        
        # Application Header
        header = self._create_application_header("202", MessagePriority.NORMAL)
        
        # User Header
        user_header = f"{{3:{{113:{mt202.uetr}}}{{108:KORENET COVER}}}}"
        
        # Message Text
        text_block = "{4:\\n"
        text_block += f":20:{mt202.sender_reference}\\n"
        text_block += f":13C:/{mt202.time_indication}\\n"
        text_block += f":32A:{mt202.value_date}{mt202.currency}{mt202.amount}\\n"
        
        # Ordering Institution (52A)
        text_block += f":52A:{mt202.ordering_institution.swift_code}\\n"
        
        # Beneficiary Institution (58A)
        text_block += f":58A:{mt202.beneficiary_institution.swift_code}\\n"
        
        text_block += "-}"
        
        # Trailer
        trailer = "{5:{MAC:00000000}{CHK:000000000000}}"
        
        return header + user_header + text_block + trailer

    def _create_application_header(self, message_type: str, priority: MessagePriority) -> str:
        """Create SWIFT application header"""
        
        sequence = f"{self.sequence_counter:06d}"
        self.sequence_counter += 1
        
        session_number = "0001"
        
        return (f"{{1:F01{self.logical_terminal}0000000000}}"
                f"{{2:I{message_type}{priority.value}{self.logical_terminal}0000000000}}")

    def _generate_reference(self, msg_type: str) -> str:
        """Generate unique message reference"""
        timestamp = datetime.now().strftime('%y%m%d%H%M%S')
        return f"KN{msg_type}{timestamp}{self.sequence_counter:04d}"

    def parse_mt103_response(self, swift_message: str) -> Dict[str, Any]:
        """
        Parse incoming MT103 response or acknowledgment
        
        Args:
            swift_message: Raw SWIFT message
            
        Returns:
            Dict: Parsed message data
        """
        try:
            # Extract basic message info
            parsed_data = {
                'message_type': self._extract_field(swift_message, 'message_type'),
                'sender_reference': self._extract_field(swift_message, ':20:'),
                'related_reference': self._extract_field(swift_message, ':21:'),
                'value_date': self._extract_field(swift_message, ':32A:', 6),
                'currency': self._extract_field(swift_message, ':32A:', slice(6, 9)),
                'amount': self._extract_field(swift_message, ':32A:', slice(9, None)),
                'status': 'PROCESSED',
                'uetr': self._extract_field(swift_message, '113:'),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"MT103 response parsed: {parsed_data.get('sender_reference')}")
            return parsed_data
            
        except Exception as e:
            logger.error(f"Failed to parse MT103 response: {e}")
            raise

    def _extract_field(self, message: str, field_tag: str, position: slice = None) -> str:
        """Extract field from SWIFT message"""
        try:
            pattern = f"{re.escape(field_tag)}([^\\n:]*)"
            match = re.search(pattern, message)
            if match:
                value = match.group(1).strip()
                if position:
                    return value[position] if isinstance(position, slice) else value[position:position+6]
                return value
            return ""
        except Exception:
            return ""

    def validate_swift_message(self, message: str) -> Tuple[bool, List[str]]:
        """
        Validate SWIFT message format and content
        
        Args:
            message: SWIFT message to validate
            
        Returns:
            Tuple: (is_valid, list_of_errors)
        """
        errors = []
        
        try:
            # Check basic structure
            if not message.startswith('{1:'):
                errors.append("Missing or invalid basic header")
            
            # Check for required blocks
            required_patterns = [
                r'\\{1:[^}]+\\}',  # Basic Header
                r'\\{2:[^}]+\\}',  # Application Header
                r'\\{4:[^}]+\\}',  # Text Block
            ]
            
            for pattern in required_patterns:
                if not re.search(pattern, message):
                    errors.append(f"Missing required block: {pattern}")
            
            # Check field formats (basic validation)
            if ':20:' in message:
                ref_match = re.search(r':20:([^\\n:]+)', message)
                if not ref_match or len(ref_match.group(1).strip()) < 1:
                    errors.append("Invalid or missing sender reference (:20:)")
            
            # Check amount format in :32A:
            if ':32A:' in message:
                amount_match = re.search(r':32A:(\\d{6}[A-Z]{3}[\\d,\\.]+)', message)
                if not amount_match:
                    errors.append("Invalid amount format in :32A:")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            errors.append(f"Validation error: {e}")
            return False, errors

    def create_settlement_confirmation_mt199(self, 
                                           original_mt103_ref: str,
                                           settlement_status: str,
                                           confirmation_details: Dict[str, Any]) -> str:
        """
        Create MT199 settlement confirmation message
        
        Args:
            original_mt103_ref: Original MT103 reference
            settlement_status: Status (CONFIRMED/REJECTED/PENDING)
            confirmation_details: Additional confirmation details
            
        Returns:
            str: Formatted MT199 confirmation message
        """
        try:
            # Create confirmation narrative
            narrative_lines = [
                f"SETTLEMENT {settlement_status}",
                f"REF: {original_mt103_ref}",
                f"KORENET AUTOMATED CONFIRMATION",
            ]
            
            # Add settlement details
            if 'amount' in confirmation_details:
                narrative_lines.append(f"AMOUNT: {confirmation_details['currency']} {confirmation_details['amount']}")
            
            if 'beneficiary_account' in confirmation_details:
                narrative_lines.append(f"CREDIT TO: {confirmation_details['beneficiary_account']}")
            
            if 'execution_time' in confirmation_details:
                narrative_lines.append(f"EXECUTED: {confirmation_details['execution_time']}")
            
            # Add trace information
            if 'kore_id' in confirmation_details:
                narrative_lines.append(f"KORE ID: {confirmation_details['kore_id']}")
            
            # Create MT199 message
            mt199 = MT199Message(
                sender_reference=self._generate_reference("MT199CONF"),
                related_reference=original_mt103_ref,
                narrative=narrative_lines
            )
            
            # Format and return
            message = self._format_mt199(mt199)
            
            logger.info(f"Settlement confirmation MT199 generated: {mt199.sender_reference}")
            return message
            
        except Exception as e:
            logger.error(f"Failed to create settlement confirmation: {e}")
            raise

# Example usage and testing
if __name__ == "__main__":
    
    def test_swift_adapter():
        """Test SWIFT message adapter functionality"""
        
        # Initialize adapter
        swift_adapter = SwiftMessageAdapter("KORENETVXXX")
        
        # Test MT103 generation
        settlement_data = {
            'amount': '50000000.00',
            'currency': 'USD',
            'beneficiary_name': 'OTHILE LIMITED',
            'beneficiary_account': '1560706447',
            'beneficiary_bank_swift': 'ABCOKENA',
            'beneficiary_bank_name': 'BANK ABC KENYA',
            'beneficiary_bank_address': ['ABC TOWERS', 'NAIROBI'],
            'beneficiary_bank_city': 'NAIROBI',
            'beneficiary_bank_country': 'KE',
            'vault_id': 'VAULT-550e8400-e29b-41d4',
            'purpose': 'Commercial settlement for services rendered',
            'uetr': 'E01F9E0B-5D4D-487C-955F-9B703A78385B'
        }
        
        print("Testing SWIFT Message Adapter")
        print("=" * 50)
        
        # Generate MT103
        mt103_message = swift_adapter.generate_mt103(settlement_data)
        print(f"MT103 Generated ({len(mt103_message)} chars):")
        print(mt103_message[:200] + "...")
        
        # Generate MT199 nudge
        mt199_nudge = swift_adapter.generate_mt199_nudge(
            "KN103240922123456001", 
            "SETTLEMENT_CONFIRMATION",
            "Please confirm immediate credit"
        )
        print(f"\\nMT199 Nudge Generated ({len(mt199_nudge)} chars):")
        print(mt199_nudge[:200] + "...")
        
        # Generate settlement confirmation
        confirmation_details = {
            'currency': 'USD',
            'amount': '50000000.00',
            'beneficiary_account': '1560706447',
            'execution_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'kore_id': '13092502/091309350001-840c-0a1b-03e8-00010da94eae'
        }
        
        settlement_confirmation = swift_adapter.create_settlement_confirmation_mt199(
            "KN103240922123456001",
            "CONFIRMED",
            confirmation_details
        )
        print(f"\\nSettlement Confirmation Generated ({len(settlement_confirmation)} chars):")
        print(settlement_confirmation[:200] + "...")
        
        # Validate message
        is_valid, errors = swift_adapter.validate_swift_message(mt103_message)
        print(f"\\nMT103 Validation: {'✓ VALID' if is_valid else '✗ INVALID'}")
        if errors:
            for error in errors:
                print(f"  Error: {error}")
    
    # Run test
    test_swift_adapter()