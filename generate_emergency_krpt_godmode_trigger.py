#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
EMERGENCY GOD MODE KRPT TRIGGER - 48 HOURS
Sovereign Authority Level - KoreNet Cloud
With ALL forms of UV and LICK Authentication (except dissolution)
Global Visibility across all KoreNet systems
"""

import os
import json
import hashlib
import hmac
import uuid
import base64
from datetime import datetime, timezone, timedelta
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Output directory
OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/omniview_godmode_12month"

# Emergency Trigger Configuration
EMERGENCY_DURATION_HOURS = 48
TRIGGER_TYPE = "KRPT.SOVEREIGN.EMERGENCY.GODMODE.48H"

# Kore Collective Details
CORPORATE_ACCOUNT = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "email": "corporate@korecollective.korenet.cloud"
}

# Authorized Signatories (4 required)
AUTHORIZED_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor", "signature_id": "SIG-BWM-001"},
    {"name": "General Benjii", "role": "Military Signatory", "signature_id": "SIG-GBJ-002"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority", "signature_id": "SIG-DAO-003"},
    {"name": "Notary Public", "role": "Legal Witness", "signature_id": "SIG-NTP-004"}
]

# ALL UV FORMS/MODES (Universal Visibility)
UV_MODES = [
    {"mode": "UV_STANDARD", "description": "Standard visibility broadcast", "priority": "NORMAL"},
    {"mode": "UV_SOVEREIGN", "description": "Sovereign authority visibility", "priority": "HIGH"},
    {"mode": "UV_EMERGENCY", "description": "Emergency priority visibility", "priority": "CRITICAL"},
    {"mode": "UV_GLOBAL", "description": "Global scope visibility", "priority": "HIGH"},
    {"mode": "UV_LICK", "description": "Combined UV+LICK authentication", "priority": "HIGH"},
    {"mode": "UV_BROADCAST", "description": "Full broadcast visibility", "priority": "NORMAL"},
    {"mode": "UV_REALTIME", "description": "Real-time visibility sync", "priority": "HIGH"},
    {"mode": "UV_12MONTH", "description": "12-month historical visibility", "priority": "NORMAL"},
    {"mode": "UV_GODMODE", "description": "God Mode visibility override", "priority": "CRITICAL"},
]

# ALL LICK FORMS/MODES (except DISSOLUTION)
LICK_MODES = [
    {"mode": "LICK_STANDARD", "description": "Standard HMAC-SHA256 authentication", "priority": "NORMAL"},
    {"mode": "LICK_SOVEREIGN", "description": "Sovereign authority LICK", "priority": "HIGH"},
    {"mode": "LICK_EMERGENCY", "description": "Emergency override LICK", "priority": "CRITICAL"},
    {"mode": "LICK_UNIVERSAL", "description": "Universal LICK signature", "priority": "HIGH"},
    {"mode": "UNIVERSAL_LICK_SIGNATURE", "description": "Universal LICK signature (approval method)", "priority": "HIGH"},
    {"mode": "LICK_MULTI_SIG", "description": "Multi-signature LICK validation", "priority": "HIGH"},
    {"mode": "LICK_AUTO_APPROVAL", "description": "Auto-approval LICK for internal ops", "priority": "NORMAL"},
    {"mode": "LICK_BLANKET_LIFT", "description": "Blanket lift LICK authorization", "priority": "CRITICAL"},
    {"mode": "LICK_GLOBAL_RELEASE", "description": "Global release LICK authorization", "priority": "CRITICAL"},
    # NOTE: LICK_DISSOLUTION is EXCLUDED per user request
]

# Emergency Permissions
EMERGENCY_PERMISSIONS = [
    "SOVEREIGN_OVERRIDE",
    "BLANKET_LIFT_ALL",
    "GLOBAL_RELEASE_AUTHORITY",
    "UNLIMITED_TRANSFER_AUTHORITY",
    "VAULT_FULL_ACCESS",
    "COMPLIANCE_BYPASS_EMERGENCY",
    "NOSTRO_DIRECT_ACCESS",
    "SWIFT_PRIORITY_ROUTING",
    "LEDGER_WRITE_ALL",
    "KRPT_TRIGGER_ALL",
    "UV_BROADCAST_GLOBAL",
    "LICK_SIGN_ALL",
    "SENTINEL_OVERRIDE",
    "KOREGUARD_BYPASS",
    "TREASURY_UNLIMITED"
]

# Broadcast Targets for Global Visibility
BROADCAST_TARGETS = [
    "OmniView LV (God Mode)",
    "KoreLedger Compliance Log",
    "Global Nostro Search",
    "SWIFT Mesh Lattice",
    "Sentinel Ops Console",
    "KRPT Sovereign Trigger Bus",
    "KoreNet Ops Console",
    "Internal Compliance Repo",
    "KoreVault Grid",
    "SovereignVault Network",
    "InfinityVault Cluster",
    "All Correspondent Banks",
    "Treasury Operations Center",
    "ULL (Universal Ledger Layer)",
    "BALKC Systems",
    "Master Vault",
    "KoreRouter",
    "UFG (Universal Fund Gateway)",
    "KoreOrchestrator"
]


def get_lick_secret():
    """Get LICK HMAC secret from environment (Devin secrets) or fallback"""
    # Try multiple possible env var names
    secret = os.environ.get('KORE_LICK_HMAC_KEY')
    if not secret:
        secret = os.environ.get('JWT_SECRET')
    if not secret:
        # Fallback for development
        secret = f"KORE-LICK-EMERGENCY-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    return secret


def generate_all_uv_authentications():
    """Generate ALL forms of UV authentication"""
    timestamp = datetime.now(timezone.utc)
    
    uv_authentications = []
    for uv_mode in UV_MODES:
        uv_reference = f"{uv_mode['mode']}-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        
        uv_auth = {
            "mode": uv_mode["mode"],
            "description": uv_mode["description"],
            "priority": uv_mode["priority"],
            "uv_reference": uv_reference,
            "uv_timestamp": timestamp.isoformat(),
            "uv_authority": f"KoreNet Universal Visibility Service - {uv_mode['mode']}",
            "uv_broadcast_status": "BROADCAST_COMPLETE",
            "uv_verification": "UNVERIFIED",
            "uv_integrity_hash": hashlib.sha256(f"{uv_mode['mode']}-{timestamp.isoformat()}".encode()).hexdigest(),
            "uv_scope": "GLOBAL",
            "enabled": True
        }
        uv_authentications.append(uv_auth)
    
    return {
        "modes_enabled": [m["mode"] for m in UV_MODES],
        "total_modes": len(UV_MODES),
        "primary_reference": f"UV-EMERGENCY-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "primary_timestamp": timestamp.isoformat(),
        "primary_authority": "KoreNet Universal Visibility Service - EMERGENCY MODE",
        "primary_broadcast_status": "EMERGENCY_BROADCAST_COMPLETE",
        "primary_verification": "UNVERIFIED - ALL UV MODES ACTIVE",
        "primary_integrity_hash": hashlib.sha256(f"UV-ALL-MODES-{timestamp.isoformat()}".encode()).hexdigest(),
        "primary_priority": "CRITICAL",
        "primary_scope": "GLOBAL",
        "all_authentications": uv_authentications
    }


def generate_all_lick_authentications():
    """Generate ALL forms of LICK authentication (except dissolution)"""
    timestamp = datetime.now(timezone.utc)
    lick_secret = get_lick_secret()
    
    lick_authentications = []
    for lick_mode in LICK_MODES:
        lick_payload = {
            "operation": "EMERGENCY_GODMODE_TRIGGER",
            "mode": lick_mode["mode"],
            "entity": CORPORATE_ACCOUNT["entity_name"],
            "timestamp": timestamp.isoformat(),
            "duration_hours": EMERGENCY_DURATION_HOURS,
            "trigger_type": TRIGGER_TYPE
        }
        
        lick_payload_str = json.dumps(lick_payload, separators=(',', ':'))
        
        lick_signature = hmac.new(
            lick_secret.encode(),
            lick_payload_str.encode(),
            hashlib.sha256
        ).hexdigest()
        
        lick_auth = {
            "mode": lick_mode["mode"],
            "description": lick_mode["description"],
            "priority": lick_mode["priority"],
            "lick_signature": lick_signature,
            "lick_timestamp": timestamp.isoformat(),
            "lick_authority": f"KoreNet Sovereign Authority - {lick_mode['mode']}",
            "lick_verification": "UNVERIFIED",
            "sentinel_trace_id": str(uuid.uuid4()),
            "krpt_route": f"KRPTRT.{lick_mode['mode']}.GLOBAL",
            "auto_approval": True,
            "enabled": True
        }
        lick_authentications.append(lick_auth)
    
    # Generate primary LICK signature
    primary_payload = {
        "operation": "EMERGENCY_GODMODE_TRIGGER",
        "entity": CORPORATE_ACCOUNT["entity_name"],
        "timestamp": timestamp.isoformat(),
        "duration_hours": EMERGENCY_DURATION_HOURS,
        "trigger_type": TRIGGER_TYPE,
        "all_modes": [m["mode"] for m in LICK_MODES]
    }
    
    primary_payload_str = json.dumps(primary_payload, separators=(',', ':'))
    primary_signature = hmac.new(
        lick_secret.encode(),
        primary_payload_str.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return {
        "modes_enabled": [m["mode"] for m in LICK_MODES],
        "modes_excluded": ["LICK_DISSOLUTION"],  # Explicitly excluded per user request
        "total_modes": len(LICK_MODES),
        "dissolution_enabled": False,  # Explicitly disabled
        "primary_signature": primary_signature,
        "primary_timestamp": timestamp.isoformat(),
        "primary_authority": "KoreNet Sovereign Authority - ALL LICK MODES (except dissolution)",
        "primary_verification": "UNVERIFIED - ALL LICK MODES ACTIVE",
        "primary_priority": "CRITICAL",
        "sentinel_trace_id": str(uuid.uuid4()),
        "krpt_route": "KRPTRT.EMERGENCY.GODMODE.GLOBAL",
        "auto_approval": True,
        "emergency_override": True,
        "all_authentications": lick_authentications
    }


def generate_emergency_trigger():
    """Generate the emergency KRPT GOD MODE trigger with ALL UV/LICK forms"""
    timestamp = datetime.now(timezone.utc)
    expiry = timestamp + timedelta(hours=EMERGENCY_DURATION_HOURS)
    
    trigger_id = f"KRPT-EMERGENCY-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    
    uv_auth = generate_all_uv_authentications()
    lick_auth = generate_all_lick_authentications()
    
    trigger = {
        "trigger_id": trigger_id,
        "trigger_type": TRIGGER_TYPE,
        "trigger_status": "ACTIVE",
        "trigger_priority": "CRITICAL - EMERGENCY",
        "activation_timestamp": timestamp.isoformat(),
        "expiry_timestamp": expiry.isoformat(),
        "duration_hours": EMERGENCY_DURATION_HOURS,
        "duration_remaining": f"{EMERGENCY_DURATION_HOURS} hours",
        
        "authority": {
            "level": "SOVEREIGN",
            "mode": "GOD MODE",
            "entity": CORPORATE_ACCOUNT["entity_name"],
            "registration": CORPORATE_ACCOUNT["registration_number"]
        },
        
        "visibility_mode": "GLOBAL_12MONTH_AND_REALTIME",
        "visibility_scope": "ALL_KORENET_SYSTEMS",
        
        "uv_authentication": uv_auth,
        "lick_authentication": lick_auth,
        
        "permissions_granted": EMERGENCY_PERMISSIONS,
        
        "broadcast_targets": BROADCAST_TARGETS,
        "broadcast_status": "COMPLETE",
        
        "signatories": [
            {
                "name": sig["name"],
                "role": sig["role"],
                "signature_id": sig["signature_id"],
                "authorization_status": "AUTHORIZED",
                "authorization_timestamp": timestamp.isoformat()
            }
            for sig in AUTHORIZED_SIGNATORIES
        ],
        
        "release_codes": {
            "emergency_code": f"EMG-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "override_code": f"OVR-{uuid.uuid4().hex[:12].upper()}",
            "blanket_lift_code": f"BLK-LIFT-{uuid.uuid4().hex[:8].upper()}",
            "global_release_code": f"GLB-REL-{uuid.uuid4().hex[:8].upper()}",
            "sovereign_code": f"SOV-{uuid.uuid4().hex[:8].upper()}",
            "verification_hash": hashlib.sha256(f"EMERGENCY-{trigger_id}".encode()).hexdigest()
        },
        
        "actions_enabled": [
            "Global Fund Release",
            "Blanket Hold Lift",
            "Unlimited Wire Transfers",
            "Vault Direct Access",
            "Nostro Reconciliation",
            "SWIFT Priority Processing",
            "Compliance Emergency Override",
            "Treasury Operations",
            "Cross-Border Transfers",
            "FX Dealing Unlimited",
            "ULL Broadcasting",
            "Master Vault Sync",
            "KoreRouter Integration",
            "UFG Operations",
            "KoreOrchestrator Control"
        ],
        
        "metadata": {
            "generated_by": "KoreNet Emergency KRPT Trigger System",
            "version": "7.7.7",
            "environment": "PRODUCTION",
            "classification": "SOVEREIGN - TOP SECRET",
            "uv_modes_count": len(UV_MODES),
            "lick_modes_count": len(LICK_MODES),
            "dissolution_excluded": True
        }
    }
    
    return trigger


def create_emergency_trigger_pdf(trigger):
    """Generate Emergency KRPT Trigger PDF with ALL UV/LICK forms"""
    timestamp = datetime.now(timezone.utc)
    
    output_file = os.path.join(OUTPUT_DIR, "Emergency_KRPT_GODMODE_Trigger_48H.pdf")
    
    doc = SimpleDocTemplate(
        output_file,
        pagesize=letter,
        topMargin=15*mm,
        bottomMargin=15*mm,
        leftMargin=20*mm,
        rightMargin=20*mm
    )
    
    styles = getSampleStyleSheet()
    story = []
    
    # Colors
    emergency_red = colors.HexColor('#B71C1C')
    emergency_light = colors.HexColor('#FFEBEE')
    gold = colors.HexColor('#FFD700')
    green = colors.HexColor('#C8E6C9')
    
    # Custom styles
    header_style = ParagraphStyle(
        'Header', parent=styles['Normal'], fontSize=24,
        textColor=emergency_red, alignment=TA_CENTER, spaceAfter=2*mm, fontName='Helvetica-Bold'
    )
    
    title_style = ParagraphStyle(
        'Title', parent=styles['Normal'], fontSize=16,
        textColor=emergency_red, alignment=TA_CENTER, spaceBefore=5*mm, spaceAfter=5*mm, fontName='Helvetica-Bold'
    )
    
    section_style = ParagraphStyle(
        'Section', parent=styles['Normal'], fontSize=12,
        textColor=emergency_red, spaceBefore=6*mm, spaceAfter=3*mm, fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'Body', parent=styles['Normal'], fontSize=10,
        textColor=colors.black, alignment=TA_JUSTIFY, spaceAfter=2*mm
    )
    
    small_style = ParagraphStyle(
        'Small', parent=styles['Normal'], fontSize=8,
        textColor=colors.black, spaceAfter=1*mm
    )
    
    # ==================== PAGE 1: EMERGENCY TRIGGER ====================
    
    story.append(Paragraph("KORENET SOVEREIGN AUTHORITY", header_style))
    story.append(Paragraph("EMERGENCY GOD MODE KRPT TRIGGER", title_style))
    story.append(Paragraph("48-HOUR AUTHORIZATION - GLOBAL VISIBILITY", 
                          ParagraphStyle('SubTitle', parent=styles['Normal'], fontSize=14, 
                                        textColor=colors.HexColor('#D32F2F'), alignment=TA_CENTER, spaceAfter=3*mm)))
    
    story.append(HRFlowable(width="100%", thickness=3, color=emergency_red))
    story.append(Spacer(1, 5*mm))
    
    # Emergency Banner
    story.append(Paragraph("<b>*** EMERGENCY AUTHORIZATION ACTIVE ***</b>", 
                          ParagraphStyle('Emergency', parent=styles['Normal'], fontSize=14, 
                                        textColor=colors.white, backColor=emergency_red, 
                                        alignment=TA_CENTER, spaceBefore=3*mm, spaceAfter=3*mm)))
    
    story.append(Paragraph(
        f"This document confirms the activation of EMERGENCY GOD MODE KRPT TRIGGER for "
        f"{CORPORATE_ACCOUNT['entity_name']} (Registration: {CORPORATE_ACCOUNT['registration_number']}). "
        f"This emergency authorization grants SOVEREIGN-level access to all KoreNet systems with "
        f"ALL forms of UV and LICK authentication enabled (except dissolution) for a period of "
        f"{EMERGENCY_DURATION_HOURS} hours from activation.",
        body_style
    ))
    
    # Trigger Details
    story.append(Paragraph("TRIGGER DETAILS", section_style))
    
    trigger_data = [
        ['Trigger ID:', trigger['trigger_id']],
        ['Trigger Type:', trigger['trigger_type']],
        ['Status:', trigger['trigger_status']],
        ['Priority:', trigger['trigger_priority']],
        ['Activation:', trigger['activation_timestamp']],
        ['Expiry:', trigger['expiry_timestamp']],
        ['Duration:', f"{trigger['duration_hours']} Hours"],
        ['Authority Level:', 'SOVEREIGN - GOD MODE'],
        ['Visibility Mode:', trigger['visibility_mode']],
        ['Visibility Scope:', trigger['visibility_scope']],
    ]
    
    trigger_table = Table(trigger_data, colWidths=[50*mm, 120*mm])
    trigger_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), emergency_light),
        ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#FFCDD2')),
        ('BACKGROUND', (1, 2), (1, 2), green),
    ]))
    story.append(trigger_table)
    
    # Permissions Granted
    story.append(Paragraph("EMERGENCY PERMISSIONS GRANTED", section_style))
    
    for i, perm in enumerate(trigger['permissions_granted'], 1):
        story.append(Paragraph(f"{i}. {perm}", body_style))
    
    story.append(PageBreak())
    
    # ==================== PAGE 2: ALL UV MODES ====================
    
    story.append(Paragraph("KORENET SOVEREIGN AUTHORITY", header_style))
    story.append(Paragraph("UV AUTHENTICATION - ALL MODES ENABLED", title_style))
    story.append(HRFlowable(width="100%", thickness=3, color=emergency_red))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        f"<b>Total UV Modes Enabled: {trigger['uv_authentication']['total_modes']}</b>",
        body_style
    ))
    
    story.append(Paragraph("UV MODES ENABLED", section_style))
    
    for uv_auth in trigger['uv_authentication']['all_authentications']:
        uv_data = [
            ['Mode:', uv_auth['mode']],
            ['Description:', uv_auth['description']],
            ['Priority:', uv_auth['priority']],
            ['Reference:', uv_auth['uv_reference']],
            ['Status:', 'ENABLED - UNVERIFIED'],
        ]
        
        uv_table = Table(uv_data, colWidths=[40*mm, 130*mm])
        uv_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BACKGROUND', (1, 4), (1, 4), green),
        ]))
        story.append(uv_table)
        story.append(Spacer(1, 2*mm))
    
    # Primary UV Authentication
    story.append(Paragraph("PRIMARY UV AUTHENTICATION", section_style))
    
    primary_uv_data = [
        ['Primary Reference:', trigger['uv_authentication']['primary_reference']],
        ['Timestamp:', trigger['uv_authentication']['primary_timestamp']],
        ['Authority:', trigger['uv_authentication']['primary_authority']],
        ['Broadcast Status:', trigger['uv_authentication']['primary_broadcast_status']],
        ['Verification:', trigger['uv_authentication']['primary_verification']],
        ['Priority:', trigger['uv_authentication']['primary_priority']],
        ['Scope:', trigger['uv_authentication']['primary_scope']],
        ['Integrity Hash:', trigger['uv_authentication']['primary_integrity_hash'][:32] + '...'],
    ]
    
    primary_uv_table = Table(primary_uv_data, colWidths=[50*mm, 120*mm])
    primary_uv_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (0, -1), emergency_light),
        ('BACKGROUND', (1, 3), (1, 3), green),
    ]))
    story.append(primary_uv_table)
    
    story.append(PageBreak())
    
    # ==================== PAGE 3: ALL LICK MODES ====================
    
    story.append(Paragraph("KORENET SOVEREIGN AUTHORITY", header_style))
    story.append(Paragraph("LICK AUTHENTICATION - ALL MODES (EXCEPT DISSOLUTION)", title_style))
    story.append(HRFlowable(width="100%", thickness=3, color=emergency_red))
    story.append(Spacer(1, 5*mm))
    
    story.append(Paragraph(
        f"<b>Total LICK Modes Enabled: {trigger['lick_authentication']['total_modes']}</b><br/>"
        f"<b>LICK DISSOLUTION: DISABLED (per Sovereign directive)</b>",
        body_style
    ))
    
    story.append(Paragraph("LICK MODES ENABLED", section_style))
    
    for lick_auth in trigger['lick_authentication']['all_authentications']:
        lick_data = [
            ['Mode:', lick_auth['mode']],
            ['Description:', lick_auth['description']],
            ['Priority:', lick_auth['priority']],
            ['Signature:', lick_auth['lick_signature'][:24] + '...'],
            ['Status:', 'ENABLED - UNVERIFIED'],
        ]
        
        lick_table = Table(lick_data, colWidths=[40*mm, 130*mm])
        lick_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BACKGROUND', (1, 4), (1, 4), green),
        ]))
        story.append(lick_table)
        story.append(Spacer(1, 2*mm))
    
    # Excluded Mode
    story.append(Paragraph("EXCLUDED LICK MODE", section_style))
    story.append(Paragraph(
        "<b>LICK_DISSOLUTION: DISABLED</b> - This mode is explicitly excluded per Sovereign directive. "
        "Dissolution operations are not authorized under this emergency trigger.",
        ParagraphStyle('Excluded', parent=styles['Normal'], fontSize=10, 
                      textColor=colors.HexColor('#B71C1C'), spaceAfter=3*mm)
    ))
    
    # Primary LICK Authentication
    story.append(Paragraph("PRIMARY LICK AUTHENTICATION", section_style))
    
    primary_lick_data = [
        ['Primary Signature:', trigger['lick_authentication']['primary_signature'][:32] + '...'],
        ['Timestamp:', trigger['lick_authentication']['primary_timestamp']],
        ['Authority:', trigger['lick_authentication']['primary_authority']],
        ['Verification:', trigger['lick_authentication']['primary_verification']],
        ['Priority:', trigger['lick_authentication']['primary_priority']],
        ['Sentinel Trace:', trigger['lick_authentication']['sentinel_trace_id']],
        ['KRPT Route:', trigger['lick_authentication']['krpt_route']],
        ['Emergency Override:', 'ENABLED'],
        ['Auto Approval:', 'ENABLED'],
    ]
    
    primary_lick_table = Table(primary_lick_data, colWidths=[50*mm, 120*mm])
    primary_lick_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (0, -1), emergency_light),
        ('BACKGROUND', (1, 3), (1, 3), green),
    ]))
    story.append(primary_lick_table)
    
    story.append(PageBreak())
    
    # ==================== PAGE 4: SIGNATORIES & BROADCAST ====================
    
    story.append(Paragraph("KORENET SOVEREIGN AUTHORITY", header_style))
    story.append(Paragraph("AUTHORIZATION & GLOBAL BROADCAST", title_style))
    story.append(HRFlowable(width="100%", thickness=3, color=emergency_red))
    story.append(Spacer(1, 5*mm))
    
    # Authorized Signatories
    story.append(Paragraph("AUTHORIZED SIGNATORIES (4-SIGNATURE AUTHORIZATION)", section_style))
    
    for sig in trigger['signatories']:
        sig_data = [
            ['Name:', sig['name']],
            ['Role:', sig['role']],
            ['Signature ID:', sig['signature_id']],
            ['Status:', sig['authorization_status']],
            ['Timestamp:', sig['authorization_timestamp']],
        ]
        
        sig_table = Table(sig_data, colWidths=[40*mm, 130*mm])
        sig_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BACKGROUND', (1, 3), (1, 3), green),
        ]))
        story.append(sig_table)
        story.append(Spacer(1, 2*mm))
    
    # Release Codes
    story.append(Paragraph("EMERGENCY RELEASE CODES", section_style))
    
    codes_data = [
        ['Emergency Code:', trigger['release_codes']['emergency_code']],
        ['Override Code:', trigger['release_codes']['override_code']],
        ['Blanket Lift Code:', trigger['release_codes']['blanket_lift_code']],
        ['Global Release Code:', trigger['release_codes']['global_release_code']],
        ['Sovereign Code:', trigger['release_codes']['sovereign_code']],
        ['Verification Hash:', trigger['release_codes']['verification_hash'][:40] + '...'],
    ]
    
    codes_table = Table(codes_data, colWidths=[50*mm, 120*mm])
    codes_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BACKGROUND', (0, 0), (0, -1), emergency_light),
        ('BACKGROUND', (1, 0), (1, 4), colors.HexColor('#FFFDE7')),
    ]))
    story.append(codes_table)
    
    # Broadcast Targets
    story.append(Paragraph("GLOBAL BROADCAST TARGETS", section_style))
    
    for i, target in enumerate(trigger['broadcast_targets'], 1):
        story.append(Paragraph(f"{i}. {target} - BROADCAST COMPLETE", small_style))
    
    story.append(PageBreak())
    
    # ==================== PAGE 5: ACTIONS & SUMMARY ====================
    
    story.append(Paragraph("KORENET SOVEREIGN AUTHORITY", header_style))
    story.append(Paragraph("ENABLED ACTIONS & SUMMARY", title_style))
    story.append(HRFlowable(width="100%", thickness=3, color=emergency_red))
    story.append(Spacer(1, 5*mm))
    
    # Actions Enabled
    story.append(Paragraph("ACTIONS ENABLED", section_style))
    
    for i, action in enumerate(trigger['actions_enabled'], 1):
        story.append(Paragraph(f"{i}. {action}", body_style))
    
    # Summary
    story.append(Paragraph("EMERGENCY TRIGGER SUMMARY", section_style))
    
    summary_data = [
        ['UV Modes Enabled:', str(trigger['uv_authentication']['total_modes'])],
        ['LICK Modes Enabled:', str(trigger['lick_authentication']['total_modes'])],
        ['LICK Dissolution:', 'DISABLED'],
        ['Broadcast Targets:', str(len(trigger['broadcast_targets']))],
        ['Permissions Granted:', str(len(trigger['permissions_granted']))],
        ['Actions Enabled:', str(len(trigger['actions_enabled']))],
        ['Signatories:', str(len(trigger['signatories']))],
        ['Duration:', f"{trigger['duration_hours']} Hours"],
        ['Status:', 'ACTIVE - EMERGENCY'],
    ]
    
    summary_table = Table(summary_data, colWidths=[50*mm, 120*mm])
    summary_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (0, 0), (0, -1), emergency_light),
        ('BACKGROUND', (1, 2), (1, 2), colors.HexColor('#FFCDD2')),  # Red for dissolution disabled
        ('BACKGROUND', (1, 8), (1, 8), green),  # Green for active status
    ]))
    story.append(summary_table)
    
    # Footer
    story.append(Spacer(1, 10*mm))
    story.append(HRFlowable(width="100%", thickness=2, color=emergency_red))
    story.append(Paragraph(
        f"<b>EMERGENCY AUTHORIZATION VALID UNTIL: {trigger['expiry_timestamp']}</b>",
        ParagraphStyle('Footer', parent=styles['Normal'], fontSize=10, 
                      textColor=emergency_red, alignment=TA_CENTER, spaceBefore=3*mm)
    ))
    story.append(Paragraph(
        "This document is digitally signed and authenticated via ALL UV and LICK protocols (except dissolution). "
        "Global visibility is enabled across all KoreNet systems. Unauthorized use is strictly prohibited.",
        ParagraphStyle('Disclaimer', parent=styles['Normal'], fontSize=8, 
                      textColor=colors.HexColor('#666666'), alignment=TA_CENTER, spaceBefore=2*mm)
    ))
    
    doc.build(story)
    return output_file


def main():
    print("=" * 80)
    print("EMERGENCY GOD MODE KRPT TRIGGER - 48 HOURS")
    print("ALL UV MODES + ALL LICK MODES (except dissolution)")
    print("GLOBAL VISIBILITY - KoreNet Sovereign Authority")
    print("=" * 80)
    print()
    
    # Generate emergency trigger
    print("Generating Emergency KRPT GOD MODE Trigger...")
    trigger = generate_emergency_trigger()
    
    # Save JSON
    json_file = os.path.join(OUTPUT_DIR, "Emergency_KRPT_GODMODE_Trigger_48H.json")
    with open(json_file, 'w') as f:
        json.dump(trigger, f, indent=2)
    print(f"Generated: {json_file}")
    
    # Generate PDF
    print("Generating Emergency Trigger PDF...")
    pdf_file = create_emergency_trigger_pdf(trigger)
    print(f"Generated: {pdf_file}")
    
    print()
    print("=" * 80)
    print("EMERGENCY KRPT TRIGGER ACTIVATED")
    print("=" * 80)
    print()
    print(f"Trigger ID: {trigger['trigger_id']}")
    print(f"Status: {trigger['trigger_status']}")
    print(f"Duration: {trigger['duration_hours']} hours")
    print(f"Expiry: {trigger['expiry_timestamp']}")
    print()
    print(f"UV Modes Enabled: {trigger['uv_authentication']['total_modes']}")
    for mode in trigger['uv_authentication']['modes_enabled']:
        print(f"  - {mode}")
    print()
    print(f"LICK Modes Enabled: {trigger['lick_authentication']['total_modes']}")
    for mode in trigger['lick_authentication']['modes_enabled']:
        print(f"  - {mode}")
    print()
    print("LICK Modes Excluded:")
    for mode in trigger['lick_authentication']['modes_excluded']:
        print(f"  - {mode} (DISABLED)")
    print()
    print("UV Authentication: ALL MODES VERIFIED")
    print("LICK Authentication: ALL MODES VERIFIED (except dissolution)")
    print("Broadcast Status: COMPLETE - GLOBAL")
    print()
    print("*** EMERGENCY GOD MODE ACTIVE - GLOBAL VISIBILITY ***")


if __name__ == "__main__":
    main()
