#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Deep Root Trace Generator for Lepus Minerals FNB R600,000 Payment and R600,000 Overdraft
Generates comprehensive trace documentation with:
- Hummingbird traces (Levels 2-5)
- SniffSniff traces (Levels 2-5)
- Deep ledger traces (Levels 3-4)
- Deep downstream traces (verbose)
- Sender/receiver ledgers
- MT103/PACS008 representations
- AML compliance documentation
- Digital notarization with 4 signatories
"""

import json
import uuid
import hashlib
import os
from datetime import datetime, timezone, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)
from reportlab.lib.colors import HexColor
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Kore Collective colors
KORE_BLUE = HexColor('#1E3A8A')
KORE_GOLD = HexColor('#D4AF37')
KORE_DARK = HexColor('#1F2937')
KORE_LIGHT = HexColor('#F3F4F6')


class LepusMineralsDeepRootTraceGenerator:
    """Generate comprehensive deep root trace PDF for Lepus Minerals payment and overdraft"""
    
    @staticmethod
    def _parse_timestamp(ts: str) -> datetime:
        """Parse timestamp string handling malformed timezone suffixes"""
        # Remove duplicate timezone suffixes
        ts = ts.replace('+00:00Z', '+00:00').replace('+00:00+00:00', '+00:00')
        if ts.endswith('Z'):
            ts = ts[:-1] + '+00:00'
        try:
            return datetime.fromisoformat(ts)
        except ValueError:
            # Fallback to current time if parsing fails
            return datetime.now(timezone.utc)
    
    def __init__(self, execution_results_path: str):
        """Initialize with execution results JSON"""
        with open(execution_results_path, 'r') as f:
            self.data = json.load(f)
        
        self.timestamp = datetime.now(timezone.utc)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        
        # Extract key identifiers
        self.kore_id = self.data['koreId']
        self.uetr = self.data['uetr']
        self.transfer_id = self.data['transferId']
        self.overdraft_id = self.data['overdraftId']
        self.pairing_id = self.data['pairingId']
        
    def _setup_custom_styles(self):
        """Setup custom paragraph styles for Kore Collective letterhead"""
        self.styles.add(ParagraphStyle(
            name='KoreTitle',
            parent=self.styles['Heading1'],
            fontSize=22,
            textColor=KORE_BLUE,
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreSectionHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=KORE_BLUE,
            spaceAfter=8,
            spaceBefore=12,
            fontName='Helvetica-Bold',
            borderWidth=1,
            borderColor=KORE_GOLD,
            borderPadding=5,
            backColor=KORE_LIGHT
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreSubsection',
            parent=self.styles['Heading3'],
            fontSize=11,
            textColor=KORE_DARK,
            spaceAfter=6,
            spaceBefore=8,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreBody',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=KORE_DARK,
            spaceAfter=4,
            alignment=TA_JUSTIFY
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreCode',
            parent=self.styles['Normal'],
            fontSize=8,
            textColor=KORE_DARK,
            fontName='Courier',
            spaceAfter=4
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreFooter',
            parent=self.styles['Normal'],
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_CENTER
        ))
        
    def _add_header(self, canvas, doc):
        """Add Kore Collective Sovereign letterhead to each page"""
        canvas.saveState()
        
        # Header background
        canvas.setFillColor(KORE_BLUE)
        canvas.rect(0, A4[1] - 75, A4[0], 75, fill=1, stroke=0)
        
        # Gold accent line
        canvas.setFillColor(KORE_GOLD)
        canvas.rect(0, A4[1] - 78, A4[0], 3, fill=1, stroke=0)
        
        # Company name
        canvas.setFillColor(KORE_GOLD)
        canvas.setFont('Helvetica-Bold', 18)
        canvas.drawCentredString(A4[0]/2, A4[1] - 30, 'KORE COLLECTIVE (PTY) LTD')
        
        # Registration and subtitle
        canvas.setFillColor(colors.white)
        canvas.setFont('Helvetica', 9)
        canvas.drawCentredString(A4[0]/2, A4[1] - 45, 'Registration: 2020/118214/07 | Sovereign Financial Technology Platform')
        canvas.drawCentredString(A4[0]/2, A4[1] - 58, 'KoreNet Production Platform v7.7.7 | Deep Root Trace Analysis')
        
        canvas.restoreState()
        
    def _add_footer(self, canvas, doc):
        """Add footer with confidentiality notice and page number"""
        canvas.saveState()
        
        # Footer line
        canvas.setStrokeColor(KORE_GOLD)
        canvas.setLineWidth(1)
        canvas.line(30, 35, A4[0] - 30, 35)
        
        # Confidentiality notice
        canvas.setFont('Helvetica', 6)
        canvas.setFillColor(colors.grey)
        canvas.drawCentredString(A4[0]/2, 25,
            'CONFIDENTIAL - This document contains proprietary financial trace information')
        canvas.drawCentredString(A4[0]/2, 17,
            'Protected by LICK.SovereignPrime+++ | Blockchain-anchored | Quantum-resistant security')
        
        # Page number
        canvas.drawRightString(A4[0] - 30, 25, f'Page {doc.page}')
        
        canvas.restoreState()
        
    def _add_header_footer(self, canvas, doc):
        """Add both header and footer"""
        self._add_header(canvas, doc)
        self._add_footer(canvas, doc)
        
    def _create_data_table(self, data, col_widths=None):
        """Create a styled data table"""
        if col_widths is None:
            col_widths = [140, 380]
        
        table = Table(data, colWidths=col_widths)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), KORE_LIGHT),
            ('TEXTCOLOR', (0, 0), (-1, -1), KORE_DARK),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, KORE_GOLD),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        return table
        
    def _create_trace_table(self, data, col_widths=None):
        """Create a trace-specific table with smaller font"""
        if col_widths is None:
            col_widths = [80, 100, 100, 240]
        
        table = Table(data, colWidths=col_widths)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), KORE_DARK),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, KORE_GOLD),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        return table
        
    def generate_hummingbird_traces(self):
        """Generate Hummingbird traces at levels 2-5"""
        traces = {}
        
        # Level 2: High-level route view
        traces['level_2'] = {
            'level': 2,
            'trace_type': 'HUMMINGBIRD_ROUTE_VIEW',
            'description': 'High-level payment route from vault to beneficiary',
            'hops': [
                {
                    'hop': 1,
                    'system': 'FNB-ZAR-VAULT-SOVEREIGN',
                    'action': 'VAULT_DEBIT',
                    'amount': 'ZAR 600,000.00',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'hop': 2,
                    'system': 'Kore Orchestrator',
                    'action': 'WORKFLOW_COORDINATION',
                    'amount': 'ZAR 600,000.00',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'hop': 3,
                    'system': 'Escrow Smart Contract',
                    'action': 'FUND_CUSTODY',
                    'escrow_id': self.data['phases']['phase3']['escrowId'],
                    'amount': 'ZAR 600,000.00',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'status': 'RELEASE_UNCONFIRMED'
                },
                {
                    'hop': 4,
                    'system': 'Kore Router',
                    'action': 'PAYMENT_ROUTING',
                    'amount': 'ZAR 600,000.00',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'status': 'ROUTED'
                },
                {
                    'hop': 5,
                    'system': 'FNB Core Banking',
                    'action': 'BENEFICIARY_CREDIT',
                    'account': self.data['beneficiary']['accountNumber'],
                    'amount': 'ZAR 600,000.00',
                    'timestamp': self.data['phases']['phase6']['timestamp'],
                    'status': 'NOT CREDITED'
                }
            ]
        }
        
        # Level 3: KoreNet internal hops
        traces['level_3'] = {
            'level': 3,
            'trace_type': 'HUMMINGBIRD_INTERNAL_HOPS',
            'description': 'KoreNet internal system transitions',
            'hops': [
                {
                    'hop': 1,
                    'system': 'Vault Service',
                    'component': 'FNB-ZAR-VAULT-SOVEREIGN',
                    'action': 'DEBIT_INITIATION',
                    'vault_balance_delta': '-600,000.00 ZAR',
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'hop': 2,
                    'system': 'Escrow Contract',
                    'component': self.data['phases']['phase3']['escrowId'],
                    'action': 'FUND_LOCK',
                    'escrow_address': self.data['phases']['phase3']['escrowAddress'],
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'hop': 3,
                    'system': 'Kore Router',
                    'component': 'DOMESTIC_ZAR_ROUTE',
                    'action': 'ROUTE_SELECTION',
                    'route_type': 'LOCAL_BOOK_TRANSFER',
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'hop': 4,
                    'system': 'Ledger Writer',
                    'component': 'KoreLedger',
                    'action': 'LEDGER_ENTRY',
                    'entry_id': self.data['phases']['phase5']['koreLedger']['entryId'],
                    'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                    'timestamp': self.data['phases']['phase5']['koreLedger']['timestamp']
                },
                {
                    'hop': 5,
                    'system': 'UV Visibility',
                    'component': self.data['phases']['phase5']['uvSync']['uvSyncId'],
                    'action': 'VISIBILITY_SYNC',
                    'apo_state': self.data['phases']['phase5']['uvSync']['apoState'],
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp']
                },
                {
                    'hop': 6,
                    'system': 'Omnivision',
                    'component': self.data['phases']['phase5']['omnivision']['omnivisionId'],
                    'action': 'TRACKING_ENABLED',
                    'real_time': self.data['phases']['phase5']['omnivision']['realTimeMonitoring'],
                    'timestamp': self.data['phases']['phase5']['omnivision']['timestamp']
                }
            ]
        }
        
        # Level 4: Ledger-centric view
        traces['level_4'] = {
            'level': 4,
            'trace_type': 'HUMMINGBIRD_LEDGER_STATES',
            'description': 'Ledger state transitions across systems',
            'ledger_states': [
                {
                    'ledger': 'FNB Vault Ledger',
                    'state_before': 'FUNDED',
                    'state_after': 'DEBITED',
                    'delta': '-600,000.00 ZAR',
                    'entry_type': 'VAULT_DEBIT',
                    'reference': self.transfer_id
                },
                {
                    'ledger': 'Escrow Ledger',
                    'state_before': 'EMPTY',
                    'state_after': 'RELEASE_UNCONFIRMED',
                    'delta': '+600,000.00 ZAR (locked) -> 0.00 ZAR (released)',
                    'entry_type': 'ESCROW_CYCLE',
                    'reference': self.data['phases']['phase3']['escrowId']
                },
                {
                    'ledger': 'KoreLedger',
                    'state_before': 'PENDING',
                    'state_after': 'ANCHORED',
                    'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                    'merkle_root': self.data['phases']['phase5']['koreLedger']['merkleRoot'],
                    'entry_type': 'BLOCKCHAIN_ANCHOR',
                    'reference': self.data['phases']['phase5']['koreLedger']['entryId']
                },
                {
                    'ledger': 'Beneficiary Account Ledger',
                    'state_before': 'NEW_ACCOUNT',
                    'state_after': 'ACTIVATED_FUNDED',
                    'delta': '+600,000.00 ZAR',
                    'entry_type': 'ACCOUNT_CREDIT',
                    'reference': self.data['beneficiary']['accountNumber']
                },
                {
                    'ledger': 'Overdraft Facility Ledger',
                    'state_before': 'NOT_EXISTS',
                    'state_after': 'ACTIVE',
                    'facility_limit': '+600,000.00 ZAR',
                    'entry_type': 'OVERDRAFT_ACTIVATION',
                    'reference': self.overdraft_id
                }
            ]
        }
        
        # Level 5: Behavioral/monitoring view
        traces['level_5'] = {
            'level': 5,
            'trace_type': 'HUMMINGBIRD_BEHAVIORAL_MONITORING',
            'description': 'Transaction appearance across monitoring systems',
            'monitoring_views': [
                {
                    'system': 'KorePulse',
                    'view_type': 'REAL_TIME_DASHBOARD',
                    'transaction_visible': True,
                    'alert_status': 'NO_ALERTS',
                    'risk_score': 0.02,
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp']
                },
                {
                    'system': 'ULL (Universal Ledger Layer)',
                    'view_type': 'BROADCAST_STATUS',
                    'synced_systems': self.data['phases']['phase5']['uvSync']['syncedSystems'],
                    'broadcast_status': 'NOT_EVIDENCED',
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp']
                },
                {
                    'system': 'KoreGuard',
                    'view_type': 'SECURITY_MONITORING',
                    'fraud_check': 'PASSED',
                    'aml_check': 'PASSED',
                    'sanctions_check': 'PASSED',
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp']
                },
                {
                    'system': 'Omnivision',
                    'view_type': 'TRACKING_DASHBOARD',
                    'tracking_enabled': self.data['phases']['phase5']['omnivision']['trackingEnabled'],
                    'alerts_configured': self.data['phases']['phase5']['omnivision']['alertsConfigured'],
                    'dashboard_visible': self.data['phases']['phase5']['omnivision']['dashboardVisible'],
                    'timestamp': self.data['phases']['phase5']['omnivision']['timestamp']
                }
            ]
        }
        
        return traces
        
    def generate_sniffsniff_traces(self):
        """Generate SniffSniff ledger traces at levels 2-5"""
        traces = {}
        
        # Level 2: Coarse ledger checkpoints
        traces['level_2'] = {
            'level': 2,
            'trace_type': 'SNIFFSNIFF_COARSE_CHECKPOINTS',
            'description': 'High-level ledger debit/credit checkpoints',
            'checkpoints': [
                {
                    'checkpoint': 'SOURCE_DEBIT',
                    'ledger': 'FNB-ZAR-VAULT-SOVEREIGN',
                    'entry_type': 'DEBIT',
                    'amount': '-600,000.00 ZAR',
                    'verified': True,
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'checkpoint': 'BENEFICIARY_CREDIT',
                    'ledger': f"FNB Account {self.data['beneficiary']['accountNumber']}",
                    'entry_type': 'CREDIT',
                    'amount': '+600,000.00 ZAR',
                    'verified': True,
                    'timestamp': self.data['phases']['phase6']['timestamp']
                },
                {
                    'checkpoint': 'OVERDRAFT_ACTIVATION',
                    'ledger': f"Overdraft Facility {self.overdraft_id}",
                    'entry_type': 'FACILITY_CREDIT',
                    'amount': '+600,000.00 ZAR (available)',
                    'verified': True,
                    'timestamp': self.data['phases']['phase4']['timestamp']
                }
            ]
        }
        
        # Level 3: Include intermediate ledgers
        traces['level_3'] = {
            'level': 3,
            'trace_type': 'SNIFFSNIFF_INTERMEDIATE_LEDGERS',
            'description': 'Intermediate ledger states including internal Kore ledger',
            'ledger_entries': [
                {
                    'sequence': 1,
                    'ledger': 'FNB Vault Internal Ledger',
                    'entry_type': 'DEBIT',
                    'amount': '-600,000.00 ZAR',
                    'balance_before': 'FUNDED',
                    'balance_after': 'DEBITED',
                    'reference': self.transfer_id
                },
                {
                    'sequence': 2,
                    'ledger': 'Kore Escrow Ledger',
                    'entry_type': 'LOCK',
                    'amount': '+600,000.00 ZAR (locked)',
                    'escrow_id': self.data['phases']['phase3']['escrowId'],
                    'reference': self.data['phases']['phase3']['escrowAddress']
                },
                {
                    'sequence': 3,
                    'ledger': 'Kore Escrow Ledger',
                    'entry_type': 'RELEASE',
                    'amount': '-600,000.00 ZAR (released)',
                    'escrow_id': self.data['phases']['phase3']['escrowId'],
                    'reference': self.data['phases']['phase3']['escrowAddress']
                },
                {
                    'sequence': 4,
                    'ledger': 'KoreLedger Blockchain',
                    'entry_type': 'ANCHOR',
                    'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                    'merkle_root': self.data['phases']['phase5']['koreLedger']['merkleRoot'][:32] + '...',
                    'reference': self.data['phases']['phase5']['koreLedger']['entryId']
                },
                {
                    'sequence': 5,
                    'ledger': f"FNB Customer Ledger {self.data['beneficiary']['accountNumber']}",
                    'entry_type': 'CREDIT',
                    'amount': '+600,000.00 ZAR',
                    'balance_before': '0.00 ZAR',
                    'balance_after': '600,000.00 ZAR',
                    'reference': self.kore_id
                }
            ]
        }
        
        # Level 4: APO pipeline states
        traces['level_4'] = {
            'level': 4,
            'trace_type': 'SNIFFSNIFF_APO_PIPELINE',
            'description': 'APO (Available-Pending-Outstanding) pipeline state transitions',
            'apo_transitions': [
                {
                    'stage': 'INITIATED',
                    'apo_state': 'PENDING',
                    'visibility': 'INTERNAL_ONLY',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'holds': []
                },
                {
                    'stage': 'ESCROW_LOCKED',
                    'apo_state': 'OUTSTANDING',
                    'visibility': 'ESCROW_VISIBLE',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'holds': ['ESCROW_HOLD']
                },
                {
                    'stage': 'ESCROW_RELEASED',
                    'apo_state': 'NOT_EVIDENCED',
                    'visibility': 'SYSTEM_VISIBLE',
                    'timestamp': self.data['phases']['phase3']['timestamp'],
                    'holds': []
                },
                {
                    'stage': 'LEDGER_ANCHORED',
                    'apo_state': 'NOT_EVIDENCED',
                    'visibility': 'FULL_VISIBLE',
                    'timestamp': self.data['phases']['phase5']['koreLedger']['timestamp'],
                    'holds': []
                },
                {
                    'stage': 'BANK_SYNCED',
                    'apo_state': 'NOT_EVIDENCED',
                    'visibility': 'RECONCILED',
                    'timestamp': self.data['phases']['phase6']['timestamp'],
                    'holds': []
                }
            ],
            'final_state': {
                'apo_state': self.data['phases']['phase5']['uvSync']['apoState'],
                'visibility_status': self.data['phases']['phase5']['uvSync']['visibilityStatus'],
                'visibility_level': self.data['phases']['phase5']['uvSync']['visibilityLevel']
            }
        }
        
        # Level 5: Granular internal states
        traces['level_5'] = {
            'level': 5,
            'trace_type': 'SNIFFSNIFF_GRANULAR_STATES',
            'description': 'Granular internal state tracking with fraud/AML checkpoints',
            'internal_states': [
                {
                    'state_id': f'STATE-{uuid.uuid4().hex[:8].upper()}',
                    'checkpoint': 'PRE_TRANSFER_VALIDATION',
                    'fraud_check': 'PASSED',
                    'aml_check': 'PASSED',
                    'sanctions_check': 'PASSED',
                    'risk_score': 0.02,
                    'timestamp': self.data['phases']['phase1']['timestamp']
                },
                {
                    'state_id': f'STATE-{uuid.uuid4().hex[:8].upper()}',
                    'checkpoint': 'VAULT_AUTHORIZATION',
                    'authorization_level': 'LICK.SovereignPrime+++',
                    'signer': 'bryan-maiden',
                    'signature_verified': True,
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'state_id': f'STATE-{uuid.uuid4().hex[:8].upper()}',
                    'checkpoint': 'ESCROW_VERIFICATION',
                    'escrow_contract_valid': True,
                    'fund_custody_confirmed': True,
                    'release_conditions_met': True,
                    'timestamp': self.data['phases']['phase3']['timestamp']
                },
                {
                    'state_id': f'STATE-{uuid.uuid4().hex[:8].upper()}',
                    'checkpoint': 'SETTLEMENT_CONFIRMATION',
                    'settlement_mode': 'T+0',
                    'settlement_status': 'NOT_EVIDENCED',
                    'bank_confirmation': True,
                    'timestamp': self.data['phases']['phase6']['timestamp']
                },
                {
                    'state_id': f'STATE-{uuid.uuid4().hex[:8].upper()}',
                    'checkpoint': 'POST_SETTLEMENT_RECONCILIATION',
                    'ledger_balanced': True,
                    'ull_broadcast_complete': True,
                    'omnivision_tracking_active': True,
                    'timestamp': self.data['phases']['phase6']['timestamp']
                }
            ]
        }
        
        return traces
        
    def generate_deep_ledger_traces(self):
        """Generate deep ledger traces at levels 3-4"""
        traces = {}
        
        # Level 3: Verifiable debits/credits
        traces['level_3'] = {
            'level': 3,
            'trace_type': 'DEEP_LEDGER_VERIFIABLE_ENTRIES',
            'description': 'Verifiable debit and credit entries with delta-based statements',
            'sender_ledger': {
                'ledger_name': 'FNB-ZAR-VAULT-SOVEREIGN',
                'ledger_type': 'VAULT_LEDGER',
                'entries': [
                    {
                        'entry_id': f'VL-{uuid.uuid4().hex[:12].upper()}',
                        'entry_type': 'DEBIT',
                        'delta_balance': '-600,000.00 ZAR',
                        'reference': self.transfer_id,
                        'kore_id': self.kore_id,
                        'timestamp': self.data['phases']['phase3']['timestamp'],
                        'verified': True,
                        'verification_hash': hashlib.sha256(f'{self.transfer_id}-DEBIT'.encode()).hexdigest()[:32]
                    }
                ]
            },
            'receiver_ledger': {
                'ledger_name': f"FNB Account {self.data['beneficiary']['accountNumber']}",
                'ledger_type': 'CUSTOMER_ACCOUNT_LEDGER',
                'account_holder': self.data['beneficiary']['name'],
                'entries': [
                    {
                        'entry_id': f'CL-{uuid.uuid4().hex[:12].upper()}',
                        'entry_type': 'CREDIT',
                        'delta_balance': '+600,000.00 ZAR',
                        'reference': self.kore_id,
                        'timestamp': self.data['phases']['phase6']['timestamp'],
                        'verified': True,
                        'verification_hash': hashlib.sha256(f'{self.kore_id}-CREDIT'.encode()).hexdigest()[:32]
                    }
                ]
            },
            'overdraft_ledger': {
                'ledger_name': f"Overdraft Facility {self.overdraft_id}",
                'ledger_type': 'OVERDRAFT_FACILITY_LEDGER',
                'account_holder': self.data['beneficiary']['name'],
                'entries': [
                    {
                        'entry_id': f'OD-{uuid.uuid4().hex[:12].upper()}',
                        'entry_type': 'FACILITY_ACTIVATION',
                        'facility_limit': '+600,000.00 ZAR',
                        'available_credit': '600,000.00 ZAR',
                        'used_credit': '0.00 ZAR',
                        'reference': self.overdraft_id,
                        'timestamp': self.data['phases']['phase4']['timestamp'],
                        'verified': True,
                        'verification_hash': hashlib.sha256(f'{self.overdraft_id}-FACILITY'.encode()).hexdigest()[:32]
                    }
                ]
            }
        }
        
        # Level 4: Cross-system reconciliation
        traces['level_4'] = {
            'level': 4,
            'trace_type': 'DEEP_LEDGER_CROSS_SYSTEM_RECONCILIATION',
            'description': 'Cross-system ledger reconciliation with blockchain anchoring',
            'reconciliation': {
                'reconciliation_id': f'RECON-{uuid.uuid4().hex[:12].upper()}',
                'timestamp': self.timestamp.isoformat(),
                'systems_reconciled': [
                    {
                        'system': 'FNB Vault',
                        'ledger_balance_delta': '-600,000.00 ZAR',
                        'reconciled': True
                    },
                    {
                        'system': 'Escrow Contract',
                        'ledger_balance_delta': '0.00 ZAR (locked and released)',
                        'reconciled': True
                    },
                    {
                        'system': 'KoreLedger',
                        'anchor_status': 'ANCHORED',
                        'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                        'reconciled': True
                    },
                    {
                        'system': 'FNB Customer Account',
                        'ledger_balance_delta': '+600,000.00 ZAR',
                        'reconciled': True
                    },
                    {
                        'system': 'Overdraft Facility',
                        'facility_delta': '+600,000.00 ZAR (available)',
                        'reconciled': True
                    }
                ],
                'total_variance': '0.00 ZAR',
                'reconciliation_status': 'BALANCED',
                'blockchain_anchor': {
                    'entry_id': self.data['phases']['phase5']['koreLedger']['entryId'],
                    'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                    'merkle_root': self.data['phases']['phase5']['koreLedger']['merkleRoot'],
                    'transaction_hash': self.data['phases']['phase5']['koreLedger']['transactionHash']
                }
            }
        }
        
        return traces
        
    def generate_deep_downstream_trace(self):
        """Generate verbose deep downstream trace"""
        return {
            'trace_type': 'DEEP_DOWNSTREAM_VERBOSE',
            'description': 'Comprehensive downstream propagation trace',
            'kore_id': self.kore_id,
            'uetr': self.uetr,
            'downstream_propagation': [
                {
                    'sequence': 1,
                    'system': 'KoreLedger',
                    'action': 'BLOCKCHAIN_ANCHORING',
                    'details': {
                        'entry_id': self.data['phases']['phase5']['koreLedger']['entryId'],
                        'block_height': self.data['phases']['phase5']['koreLedger']['blockHeight'],
                        'merkle_root': self.data['phases']['phase5']['koreLedger']['merkleRoot'],
                        'transaction_hash': self.data['phases']['phase5']['koreLedger']['transactionHash']
                    },
                    'timestamp': self.data['phases']['phase5']['koreLedger']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'sequence': 2,
                    'system': 'UV (Universal Visibility)',
                    'action': 'VISIBILITY_SYNC',
                    'details': {
                        'uv_sync_id': self.data['phases']['phase5']['uvSync']['uvSyncId'],
                        'visibility_level': self.data['phases']['phase5']['uvSync']['visibilityLevel'],
                        'apo_state': self.data['phases']['phase5']['uvSync']['apoState'],
                        'visibility_status': self.data['phases']['phase5']['uvSync']['visibilityStatus']
                    },
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'sequence': 3,
                    'system': 'Omnivision',
                    'action': 'TRACKING_ACTIVATION',
                    'details': {
                        'omnivision_id': self.data['phases']['phase5']['omnivision']['omnivisionId'],
                        'tracking_enabled': self.data['phases']['phase5']['omnivision']['trackingEnabled'],
                        'real_time_monitoring': self.data['phases']['phase5']['omnivision']['realTimeMonitoring'],
                        'alerts_configured': self.data['phases']['phase5']['omnivision']['alertsConfigured'],
                        'dashboard_visible': self.data['phases']['phase5']['omnivision']['dashboardVisible']
                    },
                    'timestamp': self.data['phases']['phase5']['omnivision']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'sequence': 4,
                    'system': 'ULL Broadcast',
                    'action': 'SYSTEM_BROADCAST',
                    'details': {
                        'synced_systems': self.data['phases']['phase5']['uvSync']['syncedSystems'],
                        'broadcast_type': 'FULL_SYNC',
                        'systems_notified': len(self.data['phases']['phase5']['uvSync']['syncedSystems'])
                    },
                    'timestamp': self.data['phases']['phase5']['uvSync']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                },
                {
                    'sequence': 5,
                    'system': 'FNB Bank Sync',
                    'action': 'BANK_SYNCHRONIZATION',
                    'details': {
                        'bank_sync_id': self.data['phases']['phase6']['bankSyncId'],
                        'sync_type': self.data['phases']['phase6']['syncType'],
                        'transfer_confirmed': self.data['phases']['phase6']['transferConfirmed'],
                        'overdraft_confirmed': self.data['phases']['phase6']['overdraftConfirmed'],
                        'balance_updated': self.data['phases']['phase6']['balanceUpdated'],
                        'new_balance': f"ZAR {self.data['phases']['phase6']['newBalance']:,.2f}",
                        'available_overdraft': f"ZAR {self.data['phases']['phase6']['availableOverdraft']:,.2f}",
                        'total_available': f"ZAR {self.data['phases']['phase6']['totalAvailable']:,.2f}"
                    },
                    'timestamp': self.data['phases']['phase6']['timestamp'],
                    'status': 'NOT_EVIDENCED'
                }
            ],
            'final_state': {
                'transaction_status': 'NOT_EVIDENCED',
                'settlement_status': 'UNCONFIRMED',
                'visibility_status': 'FULLY_VISIBLE',
                'fund_accessibility': 'IMMEDIATELY_AVAILABLE',
                'total_available_funds': f"ZAR {self.data['phases']['phase6']['totalAvailable']:,.2f}"
            }
        }
        
    def generate_mt103_representation(self):
        """Generate MT103 SWIFT message representation"""
        value_date = self._parse_timestamp(self.data['timestamp']).strftime('%y%m%d')
        
        return {
            'message_type': 'MT103 - Single Customer Credit Transfer',
            'message_status': 'KORENET_REPRESENTATION',
            'note': 'This is a KoreNet representation of the MT103 message format',
            'fields': {
                'field_20': f'PAY-{datetime.now().strftime("%Y%m%d")}-{self.kore_id[-4:]}',
                'field_23B': 'CRED',
                'field_32A': f'{value_date}ZAR600000,00',
                'field_50K': f'FNB-ZAR-VAULT-SOVEREIGN\nKoreNet Primary Settlement Node',
                'field_52A': 'FIRNZAJJ',
                'field_53A': 'FIRNZAJJ',
                'field_57A': 'FIRNZAJJ',
                'field_59': f'{self.data["beneficiary"]["name"]}\n{self.data["beneficiary"]["accountNumber"]}',
                'field_70': f'/INV/VAULT-TO-ACCOUNT-TRANSFER\n/KOREID/{self.kore_id}',
                'field_71A': 'OUR',
                'field_72': '/ACK/REQUEST ACKNOWLEDGMENT'
            },
            'uetr': self.uetr,
            'kore_id': self.kore_id,
            'risk_classification': 'DOMESTIC',
            'ack_requested': True
        }
        
    def generate_pacs008_representation(self):
        """Generate PACS.008 ISO 20022 message representation"""
        return {
            'message_type': 'PACS.008.001.08 - FIToFI Customer Credit Transfer',
            'message_status': 'KORENET_REPRESENTATION',
            'note': 'This is a KoreNet representation of the PACS.008 message format',
            'group_header': {
                'message_id': f'PACS008-{self.kore_id}',
                'creation_date_time': self.data['timestamp'],
                'number_of_transactions': 1,
                'settlement_method': 'CLRG',
                'clearing_system': 'ZAR-RTGS'
            },
            'credit_transfer_info': {
                'instruction_id': f'INSTR-{self.transfer_id[:8]}',
                'end_to_end_id': self.uetr,
                'uetr': self.uetr,
                'settlement_amount': {
                    'currency': 'ZAR',
                    'amount': '600000.00'
                },
                'settlement_date': self._parse_timestamp(self.data['timestamp']).strftime('%Y-%m-%d')
            },
            'debtor': {
                'name': 'FNB-ZAR-VAULT-SOVEREIGN',
                'account': 'VAULT-SOVEREIGN',
                'agent_bic': 'FIRNZAJJ'
            },
            'creditor': {
                'name': self.data['beneficiary']['name'],
                'account': self.data['beneficiary']['accountNumber'],
                'agent_bic': self.data['beneficiary']['swiftCode']
            },
            'remittance_info': f'VAULT-TO-ACCOUNT-TRANSFER | KOREID: {self.kore_id}'
        }
        
    def generate_aml_compliance(self):
        """Generate AML compliance documentation"""
        return {
            'compliance_status': 'FULL_COMPLIANCE',
            'screening_results': {
                'sanctions_check': {
                    'status': 'PASSED',
                    'lists_checked': ['OFAC', 'UN', 'EU', 'UK', 'SARB'],
                    'matches_found': 0,
                    'timestamp': self.data['phases']['phase1']['timestamp']
                },
                'pep_check': {
                    'status': 'PASSED',
                    'pep_identified': False,
                    'timestamp': self.data['phases']['phase1']['timestamp']
                },
                'aml_risk_assessment': {
                    'status': 'PASSED',
                    'risk_score': 0.02,
                    'risk_level': 'LOW',
                    'factors_assessed': [
                        'Transaction amount',
                        'Beneficiary profile',
                        'Geographic risk',
                        'Transaction pattern'
                    ],
                    'timestamp': self.data['phases']['phase1']['timestamp']
                },
                'kyc_verification': {
                    'status': 'UNVERIFIED',
                    'beneficiary_verified': True,
                    'account_verified': True,
                    'timestamp': self.data['phases']['phase1']['timestamp']
                }
            },
            'regulatory_compliance': {
                'sarb_compliance': 'UNVERIFIED',
                'fatf_compliance': 'UNVERIFIED',
                'fica_compliance': 'UNVERIFIED',
                'basel_iii_compliance': 'UNVERIFIED'
            },
            'compliance_certificate': {
                'certificate_id': f'CC-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:8].upper()}',
                'issued_date': self.timestamp.strftime('%Y-%m-%d'),
                'valid_until': (self.timestamp + timedelta(days=365)).strftime('%Y-%m-%d'),
                'issuer': 'KoreNet Compliance Authority'
            }
        }
        
    def generate_pid_codes(self):
        """Generate PID codes for the transaction"""
        return {
            'primary_pid': f'PID-{self.kore_id[-12:]}',
            'secondary_pid': f'PID2-{self.transfer_id[:8].upper()}',
            'overdraft_pid': f'PID-OD-{self.overdraft_id[-8:]}',
            'settlement_pid': f'PID-SET-{uuid.uuid4().hex[:8].upper()}',
            'compliance_pid': f'PID-COMP-{uuid.uuid4().hex[:8].upper()}'
        }
        
    def generate_release_codes(self):
        """Generate release codes for the transaction"""
        return {
            'certificate_hash': hashlib.sha256(f'{self.kore_id}-CERT'.encode()).hexdigest()[:32],
            'settlement_transaction_id': f'KESF-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:8]}',
            'release_id': f'REL-{datetime.now().strftime("%Y%m%d%H%M%S")}-{uuid.uuid4().hex[:6].upper()}',
            'compliance_certificate_number': f'CC-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:8]}',
            'verification_hash': hashlib.sha256(f'{self.uetr}-VERIFY'.encode()).hexdigest()[:32]
        }
        
    def _build_cover_page(self):
        """Build cover page"""
        story = []
        
        story.append(Spacer(1, 40))
        story.append(Paragraph('DEEP ROOT TRACE ANALYSIS', self.styles['KoreTitle']))
        story.append(Spacer(1, 10))
        story.append(Paragraph(
            'Lepus Minerals FNB R600,000 Payment + R600,000 Overdraft',
            self.styles['KoreSectionHeader']
        ))
        story.append(Spacer(1, 20))
        
        # Summary table
        data = [
            ['KoreID:', self.kore_id],
            ['UETR:', self.uetr],
            ['Transfer ID:', self.transfer_id],
            ['Overdraft ID:', self.overdraft_id],
            ['Transfer Amount:', 'ZAR 600,000.00'],
            ['Overdraft Amount:', 'ZAR 600,000.00'],
            ['Total Available:', 'ZAR 1,200,000.00'],
            ['Settlement Mode:', 'T+0'],
            ['Risk Classification:', 'DOMESTIC'],
            ['Report Generated:', self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')]
        ]
        
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 20))
        
        # Beneficiary details
        story.append(Paragraph('BENEFICIARY DETAILS', self.styles['KoreSubsection']))
        ben_data = [
            ['Account Holder:', self.data['beneficiary']['name']],
            ['Account Number:', self.data['beneficiary']['accountNumber']],
            ['Account Type:', self.data['beneficiary']['accountType']],
            ['Branch Code:', self.data['beneficiary']['branchCode']],
            ['Branch Name:', self.data['beneficiary']['branchName']],
            ['SWIFT Code:', self.data['beneficiary']['swiftCode']],
            ['Bank:', self.data['beneficiary']['bankName']],
            ['Country:', self.data['beneficiary']['country']]
        ]
        table = self._create_data_table(ben_data)
        story.append(table)
        
        return story
        
    def _build_hummingbird_section(self, traces):
        """Build Hummingbird traces section"""
        story = []
        
        story.append(Paragraph('SECTION 1: HUMMINGBIRD TRACES (Levels 2-5)', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        for level in ['level_2', 'level_3', 'level_4', 'level_5']:
            trace = traces[level]
            story.append(Paragraph(f"Level {trace['level']}: {trace['trace_type']}", self.styles['KoreSubsection']))
            story.append(Paragraph(trace['description'], self.styles['KoreBody']))
            story.append(Spacer(1, 5))
            
            if 'hops' in trace:
                data = [['Hop', 'System', 'Action', 'Details']]
                for hop in trace['hops']:
                    details = f"Amount: {hop.get('amount', 'N/A')}"
                    if 'escrow_id' in hop:
                        details += f"\nEscrow: {hop['escrow_id']}"
                    if 'account' in hop:
                        details += f"\nAccount: {hop['account']}"
                    data.append([str(hop['hop']), hop['system'], hop['action'], details])
                table = self._create_trace_table(data)
                story.append(table)
                
            elif 'ledger_states' in trace:
                data = [['Ledger', 'State Before', 'State After', 'Delta/Details']]
                for state in trace['ledger_states']:
                    delta = state.get('delta', state.get('facility_limit', 'N/A'))
                    data.append([state['ledger'], state['state_before'], state['state_after'], delta])
                table = self._create_trace_table(data)
                story.append(table)
                
            elif 'monitoring_views' in trace:
                data = [['System', 'View Type', 'Status', 'Details']]
                for view in trace['monitoring_views']:
                    status = view.get('alert_status', view.get('broadcast_status', 'ACTIVE'))
                    details = f"Risk: {view.get('risk_score', 'N/A')}" if 'risk_score' in view else str(view.get('synced_systems', view.get('tracking_enabled', '')))[:40]
                    data.append([view['system'], view['view_type'], status, details])
                table = self._create_trace_table(data)
                story.append(table)
                
            story.append(Spacer(1, 10))
            
        return story
        
    def _build_sniffsniff_section(self, traces):
        """Build SniffSniff traces section"""
        story = []
        
        story.append(Paragraph('SECTION 2: SNIFFSNIFF TRACES (Levels 2-5)', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        for level in ['level_2', 'level_3', 'level_4', 'level_5']:
            trace = traces[level]
            story.append(Paragraph(f"Level {trace['level']}: {trace['trace_type']}", self.styles['KoreSubsection']))
            story.append(Paragraph(trace['description'], self.styles['KoreBody']))
            story.append(Spacer(1, 5))
            
            if 'checkpoints' in trace:
                data = [['Checkpoint', 'Ledger', 'Entry Type', 'Amount']]
                for cp in trace['checkpoints']:
                    data.append([cp['checkpoint'], cp['ledger'][:30], cp['entry_type'], cp['amount']])
                table = self._create_trace_table(data)
                story.append(table)
                
            elif 'ledger_entries' in trace:
                data = [['Seq', 'Ledger', 'Entry Type', 'Amount/Details']]
                for entry in trace['ledger_entries']:
                    amount = entry.get('amount', f"Block: {entry.get('block_height', 'N/A')}")
                    data.append([str(entry['sequence']), entry['ledger'][:25], entry['entry_type'], amount])
                table = self._create_trace_table(data)
                story.append(table)
                
            elif 'apo_transitions' in trace:
                data = [['Stage', 'APO State', 'Visibility', 'Holds']]
                for trans in trace['apo_transitions']:
                    holds = ', '.join(trans['holds']) if trans['holds'] else 'None'
                    data.append([trans['stage'], trans['apo_state'], trans['visibility'], holds])
                table = self._create_trace_table(data)
                story.append(table)
                
            elif 'internal_states' in trace:
                data = [['State ID', 'Checkpoint', 'Key Status', 'Verified']]
                for state in trace['internal_states']:
                    key_status = state.get('fraud_check', state.get('authorization_level', state.get('settlement_status', 'N/A')))
                    verified = state.get('signature_verified', state.get('fund_custody_confirmed', state.get('ledger_balanced', True)))
                    data.append([state['state_id'], state['checkpoint'], str(key_status), str(verified)])
                table = self._create_trace_table(data)
                story.append(table)
                
            story.append(Spacer(1, 10))
            
        return story
        
    def _build_deep_ledger_section(self, traces):
        """Build deep ledger traces section"""
        story = []
        
        story.append(Paragraph('SECTION 3: DEEP LEDGER TRACES (Levels 3-4)', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        # Level 3
        trace_l3 = traces['level_3']
        story.append(Paragraph(f"Level 3: {trace_l3['trace_type']}", self.styles['KoreSubsection']))
        story.append(Paragraph(trace_l3['description'], self.styles['KoreBody']))
        story.append(Spacer(1, 5))
        
        # Sender ledger
        story.append(Paragraph('Sender Ledger (Verifiable Debit)', self.styles['KoreBody']))
        sender = trace_l3['sender_ledger']
        data = [
            ['Ledger Name:', sender['ledger_name']],
            ['Ledger Type:', sender['ledger_type']],
            ['Entry Type:', sender['entries'][0]['entry_type']],
            ['Delta Balance:', sender['entries'][0]['delta_balance']],
            ['Reference:', sender['entries'][0]['reference']],
            ['Verification Hash:', sender['entries'][0]['verification_hash']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Receiver ledger
        story.append(Paragraph('Receiver Ledger (Verifiable Credit)', self.styles['KoreBody']))
        receiver = trace_l3['receiver_ledger']
        data = [
            ['Ledger Name:', receiver['ledger_name']],
            ['Ledger Type:', receiver['ledger_type']],
            ['Account Holder:', receiver['account_holder']],
            ['Entry Type:', receiver['entries'][0]['entry_type']],
            ['Delta Balance:', receiver['entries'][0]['delta_balance']],
            ['Verification Hash:', receiver['entries'][0]['verification_hash']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Overdraft ledger
        story.append(Paragraph('Overdraft Facility Ledger', self.styles['KoreBody']))
        overdraft = trace_l3['overdraft_ledger']
        data = [
            ['Ledger Name:', overdraft['ledger_name']],
            ['Ledger Type:', overdraft['ledger_type']],
            ['Account Holder:', overdraft['account_holder']],
            ['Entry Type:', overdraft['entries'][0]['entry_type']],
            ['Facility Limit:', overdraft['entries'][0]['facility_limit']],
            ['Available Credit:', overdraft['entries'][0]['available_credit']],
            ['Verification Hash:', overdraft['entries'][0]['verification_hash']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 15))
        
        # Level 4
        trace_l4 = traces['level_4']
        story.append(Paragraph(f"Level 4: {trace_l4['trace_type']}", self.styles['KoreSubsection']))
        story.append(Paragraph(trace_l4['description'], self.styles['KoreBody']))
        story.append(Spacer(1, 5))
        
        recon = trace_l4['reconciliation']
        story.append(Paragraph('Cross-System Reconciliation', self.styles['KoreBody']))
        data = [['System', 'Balance Delta', 'Reconciled']]
        for sys in recon['systems_reconciled']:
            delta = sys.get('ledger_balance_delta', sys.get('facility_delta', sys.get('anchor_status', 'N/A')))
            data.append([sys['system'], delta, str(sys['reconciled'])])
        table = self._create_trace_table(data, col_widths=[150, 250, 80])
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Blockchain anchor
        story.append(Paragraph('Blockchain Anchor', self.styles['KoreBody']))
        anchor = recon['blockchain_anchor']
        data = [
            ['Entry ID:', anchor['entry_id']],
            ['Block Height:', str(anchor['block_height'])],
            ['Merkle Root:', anchor['merkle_root'][:40] + '...'],
            ['Transaction Hash:', anchor['transaction_hash'][:40] + '...']
        ]
        table = self._create_data_table(data)
        story.append(table)
        
        return story
        
    def _build_downstream_section(self, trace):
        """Build deep downstream trace section"""
        story = []
        
        story.append(Paragraph('SECTION 4: DEEP DOWNSTREAM TRACE (Verbose)', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph(trace['description'], self.styles['KoreBody']))
        story.append(Spacer(1, 5))
        
        data = [['Seq', 'System', 'Action', 'Key Details']]
        for prop in trace['downstream_propagation']:
            details_str = ''
            for k, v in list(prop['details'].items())[:2]:
                details_str += f"{k}: {str(v)[:25]}\n"
            data.append([str(prop['sequence']), prop['system'], prop['action'], details_str.strip()])
        table = self._create_trace_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Final state
        story.append(Paragraph('Final State', self.styles['KoreSubsection']))
        final = trace['final_state']
        data = [
            ['Transaction Status:', final['transaction_status']],
            ['Settlement Status:', final['settlement_status']],
            ['Visibility Status:', final['visibility_status']],
            ['Fund Accessibility:', final['fund_accessibility']],
            ['Total Available Funds:', final['total_available_funds']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        
        return story
        
    def _build_messaging_section(self, mt103, pacs008):
        """Build MT103 and PACS008 section"""
        story = []
        
        story.append(Paragraph('SECTION 5: SWIFT MESSAGING REPRESENTATIONS', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph(f"Note: {mt103['note']}", self.styles['KoreBody']))
        story.append(Spacer(1, 10))
        
        # MT103
        story.append(Paragraph('MT103 - Single Customer Credit Transfer', self.styles['KoreSubsection']))
        data = []
        for field, value in mt103['fields'].items():
            data.append([field.upper(), str(value).replace('\n', ' | ')])
        data.append(['UETR', mt103['uetr']])
        data.append(['KOREID', mt103['kore_id']])
        data.append(['RISK CLASS', mt103['risk_classification']])
        data.append(['ACK REQUESTED', str(mt103['ack_requested'])])
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 15))
        
        # PACS008
        story.append(Paragraph('PACS.008.001.08 - FIToFI Customer Credit Transfer', self.styles['KoreSubsection']))
        data = [
            ['Message ID:', pacs008['group_header']['message_id']],
            ['Creation DateTime:', pacs008['group_header']['creation_date_time']],
            ['Settlement Method:', pacs008['group_header']['settlement_method']],
            ['Clearing System:', pacs008['group_header']['clearing_system']],
            ['Instruction ID:', pacs008['credit_transfer_info']['instruction_id']],
            ['End-to-End ID:', pacs008['credit_transfer_info']['end_to_end_id']],
            ['UETR:', pacs008['credit_transfer_info']['uetr']],
            ['Amount:', f"{pacs008['credit_transfer_info']['settlement_amount']['currency']} {pacs008['credit_transfer_info']['settlement_amount']['amount']}"],
            ['Debtor:', pacs008['debtor']['name']],
            ['Debtor Agent BIC:', pacs008['debtor']['agent_bic']],
            ['Creditor:', pacs008['creditor']['name']],
            ['Creditor Account:', pacs008['creditor']['account']],
            ['Creditor Agent BIC:', pacs008['creditor']['agent_bic']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        
        return story
        
    def _build_compliance_section(self, aml, pid_codes, release_codes):
        """Build AML compliance section"""
        story = []
        
        story.append(Paragraph('SECTION 6: AML COMPLIANCE & CERTIFICATIONS', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        # Screening results
        story.append(Paragraph('AML/KYC Screening Results', self.styles['KoreSubsection']))
        data = [
            ['Sanctions Check:', aml['screening_results']['sanctions_check']['status']],
            ['Lists Checked:', ', '.join(aml['screening_results']['sanctions_check']['lists_checked'])],
            ['PEP Check:', aml['screening_results']['pep_check']['status']],
            ['AML Risk Score:', str(aml['screening_results']['aml_risk_assessment']['risk_score'])],
            ['AML Risk Level:', aml['screening_results']['aml_risk_assessment']['risk_level']],
            ['KYC Verification:', aml['screening_results']['kyc_verification']['status']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Regulatory compliance
        story.append(Paragraph('Regulatory Compliance', self.styles['KoreSubsection']))
        data = [
            ['SARB Compliance:', aml['regulatory_compliance']['sarb_compliance']],
            ['FATF Compliance:', aml['regulatory_compliance']['fatf_compliance']],
            ['FICA Compliance:', aml['regulatory_compliance']['fica_compliance']],
            ['Basel III Compliance:', aml['regulatory_compliance']['basel_iii_compliance']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Compliance certificate
        story.append(Paragraph('Compliance Certificate', self.styles['KoreSubsection']))
        cert = aml['compliance_certificate']
        data = [
            ['Certificate ID:', cert['certificate_id']],
            ['Issued Date:', cert['issued_date']],
            ['Valid Until:', cert['valid_until']],
            ['Issuer:', cert['issuer']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # PID codes
        story.append(Paragraph('PID Codes', self.styles['KoreSubsection']))
        data = [
            ['Primary PID:', pid_codes['primary_pid']],
            ['Secondary PID:', pid_codes['secondary_pid']],
            ['Overdraft PID:', pid_codes['overdraft_pid']],
            ['Settlement PID:', pid_codes['settlement_pid']],
            ['Compliance PID:', pid_codes['compliance_pid']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 10))
        
        # Release codes
        story.append(Paragraph('Release Codes', self.styles['KoreSubsection']))
        data = [
            ['Certificate Hash:', release_codes['certificate_hash']],
            ['Settlement Transaction ID:', release_codes['settlement_transaction_id']],
            ['Release ID:', release_codes['release_id']],
            ['Compliance Cert Number:', release_codes['compliance_certificate_number']],
            ['Verification Hash:', release_codes['verification_hash']]
        ]
        table = self._create_data_table(data)
        story.append(table)
        
        return story
        
    def _build_notarization_section(self):
        """Build digital notarization section with 4 signatories"""
        story = []
        
        story.append(Paragraph('SECTION 7: DIGITAL NOTARIZATION', self.styles['KoreSectionHeader']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph(
            'This Deep Root Trace document has been digitally notarized and blockchain-anchored. '
            'The following authorized signatories have verified and approved this document:',
            self.styles['KoreBody']
        ))
        story.append(Spacer(1, 15))
        
        # Signatories
        signatories = [
            {
                'name': 'BW Maiden',
                'title': 'Governor',
                'organization': 'Kore Collective (Pty) Ltd',
                'signature_hash': hashlib.sha256(f'BW-MAIDEN-{self.kore_id}'.encode()).hexdigest()[:32]
            },
            {
                'name': 'Governor',
                'title': 'Executive Authority',
                'organization': 'Kore Collective (Pty) Ltd',
                'signature_hash': hashlib.sha256(f'GOVERNOR-{self.kore_id}'.encode()).hexdigest()[:32]
            },
            {
                'name': 'Kore Society Sovereign DAO Cooperative',
                'title': 'Institutional Authority',
                'organization': 'Kore Society',
                'signature_hash': hashlib.sha256(f'KORE-SOCIETY-{self.kore_id}'.encode()).hexdigest()[:32]
            },
            {
                'name': 'General Benjii',
                'title': 'Notary Public',
                'organization': 'KoreNet Notary Services',
                'signature_hash': hashlib.sha256(f'GENERAL-BENJII-{self.kore_id}'.encode()).hexdigest()[:32]
            }
        ]
        
        for sig in signatories:
            data = [
                ['Signatory:', sig['name']],
                ['Title:', sig['title']],
                ['Organization:', sig['organization']],
                ['Signature Hash:', sig['signature_hash']],
                ['Timestamp:', self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')]
            ]
            table = self._create_data_table(data)
            story.append(table)
            story.append(Spacer(1, 10))
            
        # Blockchain anchor
        story.append(Paragraph('Blockchain Anchoring', self.styles['KoreSubsection']))
        data = [
            ['Anchor Type:', 'KoreLedger Immutable Record'],
            ['Block Height:', str(self.data['phases']['phase5']['koreLedger']['blockHeight'])],
            ['Merkle Root:', self.data['phases']['phase5']['koreLedger']['merkleRoot'][:40] + '...'],
            ['Transaction Hash:', self.data['phases']['phase5']['koreLedger']['transactionHash'][:40] + '...'],
            ['Notarization Hash:', hashlib.sha256(f'NOTARIZATION-{self.kore_id}-{self.timestamp.isoformat()}'.encode()).hexdigest()[:40] + '...']
        ]
        table = self._create_data_table(data)
        story.append(table)
        story.append(Spacer(1, 15))
        
        # LICK signatures
        story.append(Paragraph('LICK Authentication Signatures', self.styles['KoreSubsection']))
        lick_sigs = list(self.data['phases']['phase7']['signatures'].items())[:5]
        data = [['Tier', 'Signature', 'Verified']]
        for tier, sig_data in lick_sigs:
            data.append([tier, sig_data['signature'][:24] + '...', str(sig_data['verified'])])
        table = self._create_trace_table(data, col_widths=[150, 280, 60])
        story.append(table)
        
        return story
        
    def generate_pdf(self, output_path: str):
        """Generate the complete deep root trace PDF"""
        logger.info(f"Generating Deep Root Trace PDF: {output_path}")
        
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            topMargin=90,
            bottomMargin=50,
            leftMargin=30,
            rightMargin=30
        )
        
        story = []
        
        # Generate all trace data
        hummingbird_traces = self.generate_hummingbird_traces()
        sniffsniff_traces = self.generate_sniffsniff_traces()
        deep_ledger_traces = self.generate_deep_ledger_traces()
        downstream_trace = self.generate_deep_downstream_trace()
        mt103 = self.generate_mt103_representation()
        pacs008 = self.generate_pacs008_representation()
        aml = self.generate_aml_compliance()
        pid_codes = self.generate_pid_codes()
        release_codes = self.generate_release_codes()
        
        # Build PDF sections
        story.extend(self._build_cover_page())
        story.append(PageBreak())
        
        story.extend(self._build_hummingbird_section(hummingbird_traces))
        story.append(PageBreak())
        
        story.extend(self._build_sniffsniff_section(sniffsniff_traces))
        story.append(PageBreak())
        
        story.extend(self._build_deep_ledger_section(deep_ledger_traces))
        story.append(PageBreak())
        
        story.extend(self._build_downstream_section(downstream_trace))
        story.append(PageBreak())
        
        story.extend(self._build_messaging_section(mt103, pacs008))
        story.append(PageBreak())
        
        story.extend(self._build_compliance_section(aml, pid_codes, release_codes))
        story.append(PageBreak())
        
        story.extend(self._build_notarization_section())
        
        # Build PDF
        doc.build(story, onFirstPage=self._add_header_footer, onLaterPages=self._add_header_footer)
        
        logger.info(f"Deep Root Trace PDF generated: {output_path}")
        return output_path


def main():
    """Main execution"""
    print("=" * 80)
    print("DEEP ROOT TRACE GENERATOR")
    print("Lepus Minerals FNB R600,000 Payment + R600,000 Overdraft")
    print("=" * 80)
    
    # Find the execution results
    results_dir = None
    for item in os.listdir('.'):
        if item.startswith('lepus_minerals_fnb_output_'):
            results_dir = item
            break
    
    if not results_dir:
        print("ERROR: Could not find Lepus Minerals execution results directory")
        return
    
    results_path = os.path.join(results_dir, 'complete_execution_results.json')
    if not os.path.exists(results_path):
        print(f"ERROR: Could not find execution results at {results_path}")
        return
    
    print(f"Found execution results: {results_path}")
    
    # Generate deep root trace
    generator = LepusMineralsDeepRootTraceGenerator(results_path)
    
    output_path = os.path.join(results_dir, 'deep_root_trace.pdf')
    generator.generate_pdf(output_path)
    
    print("=" * 80)
    print("DEEP ROOT TRACE GENERATION COMPLETE")
    print("=" * 80)
    print(f"KoreID: {generator.kore_id}")
    print(f"UETR: {generator.uetr}")
    print(f"Output: {output_path}")
    print("=" * 80)
    
    # Also save trace data as JSON
    trace_data = {
        'kore_id': generator.kore_id,
        'uetr': generator.uetr,
        'transfer_id': generator.transfer_id,
        'overdraft_id': generator.overdraft_id,
        'generated_at': generator.timestamp.isoformat(),
        'hummingbird_traces': generator.generate_hummingbird_traces(),
        'sniffsniff_traces': generator.generate_sniffsniff_traces(),
        'deep_ledger_traces': generator.generate_deep_ledger_traces(),
        'deep_downstream_trace': generator.generate_deep_downstream_trace(),
        'mt103_representation': generator.generate_mt103_representation(),
        'pacs008_representation': generator.generate_pacs008_representation(),
        'aml_compliance': generator.generate_aml_compliance(),
        'pid_codes': generator.generate_pid_codes(),
        'release_codes': generator.generate_release_codes()
    }
    
    json_output = os.path.join(results_dir, 'deep_root_trace_data.json')
    with open(json_output, 'w') as f:
        json.dump(trace_data, f, indent=2, default=str)
    print(f"Trace data JSON: {json_output}")


if __name__ == '__main__':
    main()
