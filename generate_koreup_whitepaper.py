#!/usr/bin/env python3
"""
Generate Kore Branded KoreUp Whitepaper PDF
============================================
Creates a comprehensive KoreUp - Social & Economic Empowerment Platform
whitepaper with Kore Collective branding.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    ListFlowable, ListItem
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_GREEN = colors.HexColor('#276749')


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name='KoreTitle',
        parent=styles['Heading1'],
        fontSize=28,
        textColor=KORE_NAVY,
        spaceAfter=20,
        spaceBefore=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreSubtitle',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=KORE_LIGHT_BLUE,
        spaceAfter=15,
        spaceBefore=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique',
    ))

    styles.add(ParagraphStyle(
        name='SectionHeader',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=KORE_NAVY,
        spaceAfter=12,
        spaceBefore=20,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='SubSectionHeader',
        parent=styles['Heading3'],
        fontSize=13,
        textColor=KORE_BLUE,
        spaceAfter=8,
        spaceBefore=15,
        fontName='Helvetica-Bold',
    ))

    styles.add(ParagraphStyle(
        name='KoreBody',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        spaceAfter=10,
        spaceBefore=5,
        alignment=TA_JUSTIFY,
        leading=16,
    ))

    styles.add(ParagraphStyle(
        name='BulletText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=5,
        leftIndent=20,
        leading=14,
    ))

    styles.add(ParagraphStyle(
        name='KoreFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=KORE_GRAY,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CodeBlock',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=9,
        textColor=KORE_NAVY,
        backColor=colors.HexColor('#f7fafc'),
        spaceAfter=10,
        spaceBefore=10,
        leftIndent=10,
        rightIndent=10,
    ))

    styles.add(ParagraphStyle(
        name='Quote',
        parent=styles['Normal'],
        fontSize=11,
        textColor=KORE_GRAY,
        fontName='Helvetica-Oblique',
        leftIndent=30,
        rightIndent=30,
        spaceAfter=15,
        spaceBefore=15,
    ))

    return styles


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_green_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_GREEN),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c6f6d5')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_koreup_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREUP_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    styles = get_styles()
    story = []

    # ==================== COVER PAGE ====================
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreUp", styles['KoreTitle']))
    story.append(Paragraph("Social &amp; Economic Empowerment Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("UNIFIED SERVICES FOR HUMAN DIGNITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77777.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    # ==================== TABLE OF CONTENTS ====================
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))

    toc_items = [
        ("1. Executive Summary", "3"),
        ("2. The Challenge: Systemic Inequality", "5"),
        ("3. The KoreUp Vision", "7"),
        ("4. Platform Architecture", "9"),
        ("5. Core Programs", "11"),
        ("   5.1 KoreUBI - Universal Basic Income", "11"),
        ("   5.2 KoreHealth - Universal Medical Coverage", "13"),
        ("   5.3 KoreEdu - Universal Education Access", "15"),
        ("   5.4 KoreSkills - Skills Development & Job Matching", "17"),
        ("   5.5 KoreCommunity - Community Development", "19"),
        ("6. Unified Identity & Wallet", "21"),
        ("7. Funding Model & Sustainability", "23"),
        ("8. Technology Stack", "25"),
        ("9. Gamification & Engagement", "27"),
        ("10. Governance & Transparency", "29"),
        ("11. Security, Privacy & Compliance", "31"),
        ("12. Impact Measurement Framework", "33"),
        ("13. Deployment Roadmap", "35"),
        ("14. API Reference", "37"),
        ("15. Conclusion", "39"),
    ]

    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])

    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    story.append(PageBreak())
    story.append(Paragraph("1. EXECUTIVE SUMMARY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp is an integrated Social &amp; Economic Empowerment Platform built on the KoreNet "
        "financial infrastructure. It delivers a unified gateway to Universal Basic Income, free "
        "medical coverage, free education, skills development, job matching, and community "
        "development\u2014all accessible through a single KoreID and a single digital vault.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "Rather than fragmented social programs administered by disconnected agencies, KoreUp "
        "consolidates every human welfare service into one blockchain-verified, AI-enhanced, "
        "mobile-first platform. Every citizen receives a single account that unlocks an entire "
        "ecosystem of support, opportunity, and upward mobility.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"One identity. One wallet. Every service. Total dignity."',
        styles['Quote']
    ))

    story.append(Paragraph("Key Figures", styles['SubSectionHeader']))

    figures_data = [
        ["Metric", "Value"],
        ["Combined Annual Budget", "$6.88 Billion USD"],
        ["Core Programs", "6 (UBI, Health, Education, Skills, Work, Community)"],
        ["UBI Monthly Payment (Basic Tier)", "$1,000 USD"],
        ["Medical Coverage (Premium Tier)", "$500,000 USD/year per person"],
        ["Education Coverage (Higher Ed)", "$50,000 USD/year per student"],
        ["Funding Streams", "6+ independent revenue sources"],
        ["Settlement Time", "Instant (< 30 seconds)"],
        ["Target Poverty Elimination", "100% within 5 years"],
    ]

    figures_table = Table(figures_data, colWidths=[2.8*inch, 3.2*inch])
    figures_table.setStyle(create_table_style())
    story.append(figures_table)

    # ==================== SECTION 2: THE CHALLENGE ====================
    story.append(PageBreak())
    story.append(Paragraph("2. THE CHALLENGE: SYSTEMIC INEQUALITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "Across the developing world\u2014and particularly across the African continent\u2014billions of "
        "people remain trapped in cycles of poverty despite living on resource-rich land. Existing "
        "social programs suffer from:",
        styles['KoreBody']
    ))

    challenges = [
        "Fragmentation: Health, education, income support, and skills training are administered "
        "by separate agencies with no shared identity or data",
        "Leakage: Up to 40% of funds are lost to administrative overhead, corruption, and "
        "middlemen before reaching beneficiaries",
        "Exclusion: Paper-based eligibility systems exclude the most vulnerable populations "
        "who lack formal documentation",
        "Latency: Months-long processing times for claims, disbursements, and enrollments",
        "Opacity: Citizens cannot see how funds are allocated, spent, or measured for impact",
        "Silos: A person receiving medical care has no pathway to education support or job "
        "placement within the same system",
    ]
    for c in challenges:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("2.1 The Cost of Fragmentation", styles['SubSectionHeader']))

    cost_data = [
        ["Problem", "Annual Cost (Africa)", "People Affected"],
        ["Poverty (< $2.15/day)", "$450 Billion lost productivity", "490 million"],
        ["Preventable disease", "$180 Billion healthcare burden", "1.2 billion"],
        ["Education gap", "$220 Billion unrealized GDP", "98 million children"],
        ["Youth unemployment", "$300 Billion lost output", "72 million youth"],
        ["Aid leakage", "$40 Billion diverted funds", "All recipients"],
    ]
    cost_table = Table(cost_data, colWidths=[1.8*inch, 2.2*inch, 2*inch])
    cost_table.setStyle(create_table_style())
    story.append(cost_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreUp eliminates these systemic failures by collapsing every social service into a "
        "single, transparent, blockchain-verified platform where every dollar is traceable from "
        "source to beneficiary.",
        styles['KoreBody']
    ))

    # ==================== SECTION 3: THE KOREUP VISION ====================
    story.append(PageBreak())
    story.append(Paragraph("3. THE KOREUP VISION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp is built on a single foundational principle: every human being deserves access "
        "to income security, healthcare, education, skills development, and meaningful work\u2014"
        "delivered through one seamless digital experience.",
        styles['KoreBody']
    ))

    story.append(Paragraph("3.1 Design Principles", styles['SubSectionHeader']))

    principles = [
        "One Account, All Services: A single KoreID unlocks UBI, medical, education, "
        "skills, jobs, and community programs",
        "Mobile-First: Designed for smartphone access in low-connectivity environments "
        "with offline-capable features",
        "Zero Intermediaries: Smart contracts and blockchain settlement remove middlemen, "
        "delivering 100% of funds to beneficiaries",
        "AI-Personalized: SniffSniff AI recommends courses, jobs, health programs, and "
        "community projects tailored to each individual",
        "Transparent by Default: Every transaction, allocation, and outcome is publicly "
        "auditable on the KoreChain blockchain",
        "Gamified Engagement: Achievement badges, leaderboards, and tier bonuses incentivize "
        "active participation and community contribution",
    ]
    for p in principles:
        story.append(Paragraph(f"\u2022 {p}", styles['BulletText']))

    story.append(Paragraph("3.2 Integrated Service Model", styles['SubSectionHeader']))

    model_data = [
        ["Program", "Service", "Integration Benefit"],
        ["KoreUBI", "Monthly income payments", "Automatic enrollment for all KoreUp members"],
        ["KoreHealth", "Medical coverage &amp; claims", "Health records linked to KoreID"],
        ["KoreEdu", "Tuition &amp; learning access", "Credentials verified on blockchain"],
        ["KoreSkills", "Training &amp; certifications", "AI-powered career pathway planning"],
        ["KoreWork", "Job matching &amp; placement", "Skills-to-job algorithm matching"],
        ["KoreCommunity", "Development projects", "Volunteer work boosts UBI tier"],
    ]

    model_table = Table(model_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    model_table.setStyle(create_green_table_style())
    story.append(model_table)

    # ==================== SECTION 4: PLATFORM ARCHITECTURE ====================
    story.append(PageBreak())
    story.append(Paragraph("4. PLATFORM ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp is deployed as a module within the KoreNet ecosystem, leveraging the full "
        "power of KoreNet's settlement infrastructure, blockchain validators, compliance "
        "engine, and multi-currency vault system.",
        styles['KoreBody']
    ))

    story.append(Paragraph("4.1 System Layers", styles['SubSectionHeader']))

    layers_data = [
        ["Layer", "Components", "Responsibility"],
        ["Presentation", "KoreUp Mobile (iOS + Android), KoreUp Dashboard", "User interface, onboarding, service access"],
        ["API Gateway", "KoreNet.API, KoreUp Endpoints", "Authentication, routing, rate limiting"],
        ["Orchestration", "KoreOrchestrator, PersonaIntegrationService", "Cross-program workflow coordination"],
        ["Program Services", "KoreUBI, KoreHealth, KoreEdu, KoreSkills, KoreWork", "Domain-specific business logic"],
        ["Settlement", "KoreSettlement, Escrow Smart Contracts", "Fund distribution, bond settlement"],
        ["Identity", "KoreID Universal, Biometric Verification", "Single digital identity across all programs"],
        ["Data", "Fabric.Data, PostgreSQL, KoreChain", "Persistence, audit, blockchain anchoring"],
        ["AI/ML", "SniffSniff AI Suite, KoreUp AI Coach", "Personalization, fraud detection, recommendations"],
    ]

    layers_table = Table(layers_data, colWidths=[1.3*inch, 2.5*inch, 2.2*inch])
    layers_table.setStyle(create_table_style())
    story.append(layers_table)

    story.append(Paragraph("4.2 Deployment", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreUp runs within the korenet-umbrella Helm chart on Azure Kubernetes Service (AKS). "
        "The platform is feature-flagged via the omegaUltraSovereign configuration block "
        "(koreUp: true) and integrates with Sentinel for transaction monitoring, KorePulse "
        "for real-time observability, and the Universal Ledger Layer (ULL) for global state "
        "synchronization.",
        styles['KoreBody']
    ))

    deploy_data = [
        ["Parameter", "Value"],
        ["Kubernetes Namespace", "korenet"],
        ["Ingress Host", "koreup.korenet.cloud"],
        ["Feature Flag", "omegaUltraSovereign.features.koreUp: true"],
        ["Version", "77777.7.7"],
        ["Blockchain Mode", "PRODUCTION"],
        ["Orchestrator Persona", "PersonaType.KoreUp"],
    ]

    deploy_table = Table(deploy_data, colWidths=[2.5*inch, 3.5*inch])
    deploy_table.setStyle(create_table_style())
    story.append(deploy_table)

    # ==================== SECTION 5: CORE PROGRAMS ====================
    story.append(PageBreak())
    story.append(Paragraph("5. CORE PROGRAMS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    # --- 5.1 KoreUBI ---
    story.append(Paragraph("5.1 KoreUBI - Universal Basic Income", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreUBI guarantees a lifetime income floor for every registered citizen. Payments are "
        "issued monthly via smart contract, settled instantly through the KoreNet vault system, "
        "and backed by diversified surety bonds.",
        styles['KoreBody']
    ))

    ubi_tiers = [
        ["Tier", "Monthly (USD)", "Eligibility", "Surety Bond Value"],
        ["Basic", "$1,000", "All citizens (18+)", "$250,000 lifetime"],
        ["Enhanced", "$1,500", "Community contributors (10 hrs/month)", "$400,000 lifetime"],
        ["Premium", "$2,500", "Active contributors + special circumstances", "$750,000 lifetime"],
    ]
    ubi_table = Table(ubi_tiers, colWidths=[1.2*inch, 1.3*inch, 2*inch, 1.5*inch])
    ubi_table.setStyle(create_green_table_style())
    story.append(ubi_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph(
        "Payment distribution is fully automated: on the 1st of each month, smart contracts "
        "verify eligibility via KoreID, activate promissory bonds, calculate inflation-adjusted "
        "amounts, and execute vault-to-vault transfers in under 30 seconds. Recipients may "
        "receive payments in USD, EUR, ZAR, GBP, BTC, ETH, USDT, or KoreChain ecosystem "
        "tokens (FUX, HELP, AFRI).",
        styles['KoreBody']
    ))

    story.append(Paragraph("Bond Backing Structure", styles['SubSectionHeader']))
    bond_data = [
        ["Reserve Type", "Allocation"],
        ["Precious Metals (Gold, Silver, Platinum, Palladium)", "45%"],
        ["Stable Currency (USD, EUR, ZAR, GBP)", "25%"],
        ["Bullion-Backed Carbon Credits", "15%"],
        ["IoT-Tracked Commodities (Gold, Diamonds)", "10%"],
        ["Community Fund", "5%"],
    ]
    bond_table = Table(bond_data, colWidths=[3.5*inch, 2.5*inch])
    bond_table.setStyle(create_table_style())
    story.append(bond_table)

    story.append(Paragraph("Annual Budget: $2.52 Billion USD", styles['KoreBody']))

    # --- 5.2 KoreHealth ---
    story.append(PageBreak())
    story.append(Paragraph("5.2 KoreHealth - Universal Medical Coverage", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreHealth provides free, comprehensive medical coverage to all citizens through a "
        "surety-bond-backed insurance model with zero deductibles, zero co-pays, and instant "
        "claims settlement.",
        styles['KoreBody']
    ))

    health_tiers = [
        ["Tier", "Coverage", "Bond Value/Year"],
        ["Essential", "Primary care, emergency, vaccinations, maternity, pediatric", "$50,000"],
        ["Comprehensive", "Essential + specialists, MRI/CT, mental health, dental, vision", "$150,000"],
        ["Premium", "Comprehensive + elective procedures, alternative medicine, medical tourism", "$500,000"],
    ]
    health_table = Table(health_tiers, colWidths=[1.5*inch, 3*inch, 1.5*inch])
    health_table.setStyle(create_green_table_style())
    story.append(health_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Claims Processing Workflow", styles['SubSectionHeader']))

    claims_steps = [
        ("Step 1: Submission", "Patient submits claim via mobile app, web portal, or provider direct (KoreID + biometric)"),
        ("Step 2: AI Review", "SniffSniff Medical AI validates claim and runs fraud detection in ~30 seconds"),
        ("Step 3: Bond Activation", "Promissory bond issued via smart contract on KoreChain"),
        ("Step 4: Settlement", "Instant transfer to healthcare provider vault (< 48 hours maximum)"),
        ("Step 5: Notification", "Patient receives SMS, email, and in-app confirmation with bond details"),
    ]
    for step, desc in claims_steps:
        story.append(Paragraph(f"<b>{step}</b>: {desc}", styles['BulletText']))

    story.append(Paragraph("Annual Budget: $2.0 Billion USD", styles['KoreBody']))

    # --- 5.3 KoreEdu ---
    story.append(PageBreak())
    story.append(Paragraph("5.3 KoreEdu - Universal Education Access", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreEdu provides free education from early childhood through postgraduate study, "
        "including materials, technology, housing, and living stipends\u2014all funded through "
        "surety bonds and settled via KoreNet.",
        styles['KoreBody']
    ))

    edu_levels = [
        ["Level", "Programs", "Bond Value/Year"],
        ["Early Childhood (0-5)", "Pre-school, early learning, developmental assessment", "$10,000"],
        ["Primary (K-5)", "Public/private school, homeschool, special education", "$15,000"],
        ["Secondary (6-12)", "Middle/high school, vocational, AP courses", "$20,000"],
        ["Higher Education", "Undergraduate, masters, PhD, professional certs", "$50,000"],
        ["Lifelong Learning", "Professional dev, technical skills, languages", "$25,000"],
    ]
    edu_table = Table(edu_levels, colWidths=[1.5*inch, 3*inch, 1.5*inch])
    edu_table.setStyle(create_green_table_style())
    story.append(edu_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Special Initiatives", styles['SubSectionHeader']))

    initiatives = [
        "STEM Excellence Program: Advanced labs, research, industry mentorship ($100M/year)",
        "Arts &amp; Culture Preservation: Instruments, master classes, exhibitions ($75M/year)",
        "Youth Entrepreneurship: Seed funding up to $50K, incubators, market access ($150M/year)",
    ]
    for init in initiatives:
        story.append(Paragraph(f"\u2022 {init}", styles['BulletText']))

    story.append(Paragraph("Annual Budget: $2.36 Billion USD", styles['KoreBody']))

    # --- 5.4 KoreSkills ---
    story.append(PageBreak())
    story.append(Paragraph("5.4 KoreSkills - Skills Development &amp; Job Matching", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreSkills bridges the gap between education and employment through structured "
        "training pathways, industry certifications, and an AI-powered job matching engine "
        "that connects qualified candidates with employers in real time.",
        styles['KoreBody']
    ))

    skills_data = [
        ["Category", "Examples"],
        ["Digital Skills", "Software Development, Digital Marketing, Data Analysis, Cybersecurity, UI/UX Design"],
        ["Technical Trades", "Electrical Engineering, Plumbing/HVAC, Automotive, Construction, Renewable Energy"],
        ["Business Skills", "Entrepreneurship, Financial Literacy, Project Management, Sales, Supply Chain"],
        ["Creative Arts", "Graphic Design, Video Production, Music Production, Fashion Design, Culinary Arts"],
    ]
    skills_table = Table(skills_data, colWidths=[1.5*inch, 4.5*inch])
    skills_table.setStyle(create_table_style())
    story.append(skills_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Certification Pathway", styles['SubSectionHeader']))

    cert_data = [
        ["Stage", "Description", "Cost"],
        ["Beginner", "Foundation courses", "Free"],
        ["Intermediate", "Specialized training", "Subsidized"],
        ["Advanced", "Professional certification", "Fully funded"],
        ["Master", "Industry recognition + guaranteed placement", "Fully funded"],
    ]
    cert_table = Table(cert_data, colWidths=[1.5*inch, 2.5*inch, 2*inch])
    cert_table.setStyle(create_table_style())
    story.append(cert_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Job Matching Engine", styles['SubSectionHeader']))
    story.append(Paragraph(
        "The AI-powered job matching engine provides skills-to-job matching, salary benchmarking, "
        "career progression recommendations, and geographic opportunity mapping. Employers access "
        "job posting tools, candidate screening, interview scheduling, and onboarding support "
        "through the same platform.",
        styles['KoreBody']
    ))

    # --- 5.5 KoreCommunity ---
    story.append(PageBreak())
    story.append(Paragraph("5.5 KoreCommunity - Community Development", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreCommunity channels resources into real-world infrastructure and social projects, "
        "funded by the Community Projects Tax on gold purchases and governed by community "
        "voting combined with DAO approval.",
        styles['KoreBody']
    ))

    community_data = [
        ["Category", "Project Types"],
        ["Infrastructure", "Community centers, public parks, clean water, renewable energy"],
        ["Social Programs", "Youth mentorship, elderly care, food security, housing assistance"],
        ["Environmental", "Tree planting, waste management, wildlife conservation, sustainable agriculture"],
        ["Cultural", "Arts &amp; crafts preservation, traditional music/dance, local history, cultural festivals"],
    ]
    community_table = Table(community_data, colWidths=[1.5*inch, 4.5*inch])
    community_table.setStyle(create_green_table_style())
    story.append(community_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Funding Mechanism", styles['SubSectionHeader']))

    funding_steps = [
        ("Proposal", "Community members submit project proposals via the KoreUp platform"),
        ("Review", "Community voting combined with Kore Society DAO approval"),
        ("Funding Source", "Community Projects Tax on gold purchases"),
        ("Implementation", "Transparent milestone tracking with blockchain-anchored proof of work"),
        ("Disbursement", "Milestone-based payments released via smart contract"),
    ]
    for step, desc in funding_steps:
        story.append(Paragraph(f"<b>{step}</b>: {desc}", styles['BulletText']))

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Incentives", styles['SubSectionHeader']))
    incentives_list = [
        "Volunteers: Enhanced UBI tier eligibility",
        "Project Leaders: Leadership bonuses",
        "Successful Completion: Community impact tokens",
    ]
    for inc in incentives_list:
        story.append(Paragraph(f"\u2022 {inc}", styles['BulletText']))

    # ==================== SECTION 6: UNIFIED IDENTITY & WALLET ====================
    story.append(PageBreak())
    story.append(Paragraph("6. UNIFIED IDENTITY &amp; WALLET", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph("6.1 Single Account Architecture", styles['SubSectionHeader']))
    story.append(Paragraph(
        "Every KoreUp participant receives one KoreID that serves as their universal key to all "
        "programs. This KoreID is linked to a single multi-currency vault that receives UBI "
        "payments, processes medical claim settlements, distributes education stipends, and "
        "holds community contribution rewards.",
        styles['KoreBody']
    ))

    identity_data = [
        ["Component", "Function"],
        ["KoreID", "Universal digital identity across all programs (biometric-verified)"],
        ["Personal Vault", "Single wallet for all benefits (multi-currency: fiat + crypto)"],
        ["Unified Dashboard", "One control panel for all services, payments, and progress"],
        ["Blockchain Credentials", "Immutable skill certificates, employment history, community contributions"],
        ["AI Coach", "Personalized development plans, goal tracking, resource recommendations"],
    ]
    id_table = Table(identity_data, colWidths=[2*inch, 4*inch])
    id_table.setStyle(create_table_style())
    story.append(id_table)

    story.append(Paragraph("6.2 Mobile-First Experience", styles['SubSectionHeader']))
    story.append(Paragraph(
        "The KoreUp Mobile app (iOS + Android) provides one-tap access to all programs with "
        "the following capabilities:",
        styles['KoreBody']
    ))

    mobile_features = [
        "Real-time benefit tracking across all programs",
        "Community service logging with GPS verification",
        "Skills training marketplace with offline course access",
        "Job opportunities board with instant apply",
        "Health appointment scheduling and telemedicine",
        "Education course enrollment and virtual classrooms",
        "Peer-to-peer payments and community commerce",
    ]
    for feat in mobile_features:
        story.append(Paragraph(f"\u2022 {feat}", styles['BulletText']))

    # ==================== SECTION 7: FUNDING MODEL ====================
    story.append(PageBreak())
    story.append(Paragraph("7. FUNDING MODEL &amp; SUSTAINABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp is funded through six independent, diversified revenue streams that ensure "
        "long-term sustainability without reliance on any single source. All allocations are "
        "governed by the Kore Society Sovereign DAO and enforced by multi-signature smart "
        "contracts.",
        styles['KoreBody']
    ))

    funding_data = [
        ["Revenue Stream", "Description", "Annual Estimate"],
        ["Community Projects Tax", "Tax on gold purchases benefiting mining communities", "$1.5 Billion"],
        ["Carbon Credit Sales", "Revenue from bullion-backed carbon credits", "$1.2 Billion"],
        ["NOMFC Fund", "#NotOnMyFuckingContinent Fund allocation", "$2.0 Billion"],
        ["Sovereign DAO Treasury", "Direct allocation from Kore Society Treasury", "$1.5 Billion"],
        ["Gold Tourism Revenue", "Revenue share from Gold Experience tourism", "$480 Million"],
        ["Commodity Exchange Fees", "Trading fees from spot commodity exchange", "$200 Million"],
    ]
    funding_table = Table(funding_data, colWidths=[1.8*inch, 2.5*inch, 1.7*inch])
    funding_table.setStyle(create_table_style())
    story.append(funding_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Budget Allocation by Program", styles['SubSectionHeader']))

    allocation_data = [
        ["Program", "Annual Budget", "Share"],
        ["KoreUBI", "$2.52 Billion", "37%"],
        ["KoreEdu", "$2.36 Billion", "34%"],
        ["KoreHealth", "$2.00 Billion", "29%"],
    ]
    alloc_table = Table(allocation_data, colWidths=[2*inch, 2*inch, 2*inch])
    alloc_table.setStyle(create_green_table_style())
    story.append(alloc_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Sustainability Safeguards", styles['SubSectionHeader']))
    safeguards = [
        "6 independent revenue streams eliminate single-point-of-failure risk",
        "12-month operating capital reserve buffer",
        "8-12% projected annual revenue growth",
        "Automatic CPI-based inflation adjustment (quarterly)",
        "Blockchain-enforced budget transparency with monthly public disclosures",
    ]
    for s in safeguards:
        story.append(Paragraph(f"\u2022 {s}", styles['BulletText']))

    # ==================== SECTION 8: TECHNOLOGY STACK ====================
    story.append(PageBreak())
    story.append(Paragraph("8. TECHNOLOGY STACK", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp leverages the full KoreNet technology stack, a military-grade enterprise "
        "financial infrastructure running on .NET 9.0, gRPC, PostgreSQL, Azure Kubernetes "
        "Service, and the KoreChain blockchain.",
        styles['KoreBody']
    ))

    tech_data = [
        ["Component", "Technology", "Purpose"],
        ["Blockchain", "KoreChain (Production Mode)", "Bond issuance, credential anchoring, audit trails"],
        ["Identity", "KoreID Universal + Biometrics", "Single identity with government ID + biometric scan"],
        ["Payments", "Multi-currency Vault System", "Instant settlement across fiat, crypto, and tokens"],
        ["AI Engine", "SniffSniff AI Suite", "Fraud detection, personalization, claims analysis"],
        ["AI Coach", "KoreUp AI Coach", "Personalized development plans and goal tracking"],
        ["Mobile", "KoreUp Mobile (iOS + Android)", "Primary user interface for all services"],
        ["Web", "KoreUp Dashboard", "Administrative and power-user interface"],
        ["Data", "Fabric.Data (gRPC) + PostgreSQL", "Persistence, audit logging, reconciliation"],
        ["Messaging", "Azure Service Bus + Redis", "Event-driven architecture, pub/sub"],
        ["Orchestration", "KoreOrchestrator", "Cross-program workflow coordination"],
        ["Monitoring", "KorePulse + Sentinel", "Real-time observability and transaction monitoring"],
    ]
    tech_table = Table(tech_data, colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    tech_table.setStyle(create_table_style())
    story.append(tech_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Smart Contract Architecture", styles['SubSectionHeader']))
    story.append(Paragraph(
        "KoreUp deploys four categories of smart contracts on KoreChain:",
        styles['KoreBody']
    ))

    contracts = [
        "Bond Contracts: Surety bond issuance and lifecycle management for UBI, health, and education",
        "Payment Contracts: Automated monthly UBI distribution, claims settlement, institutional payments",
        "Credential Contracts: Immutable skill certificates, educational transcripts, employment history",
        "Governance Contracts: Community voting, DAO proposals, budget allocation enforcement",
    ]
    for c in contracts:
        story.append(Paragraph(f"\u2022 {c}", styles['BulletText']))

    # ==================== SECTION 9: GAMIFICATION ====================
    story.append(PageBreak())
    story.append(Paragraph("9. GAMIFICATION &amp; ENGAGEMENT", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp incentivizes sustained participation through a comprehensive gamification "
        "system that rewards community contribution, learning, and personal development.",
        styles['KoreBody']
    ))

    story.append(Paragraph("9.1 Achievement Badges", styles['SubSectionHeader']))

    badges_data = [
        ["Badge", "Requirement"],
        ["Community Hero", "100 volunteer hours"],
        ["Lifelong Learner", "5 courses completed"],
        ["Skills Master", "Professional certification achieved"],
        ["Job Seeker Success", "Employment achieved through KoreWork"],
        ["Green Champion", "Environmental project participation"],
    ]
    badges_table = Table(badges_data, colWidths=[2*inch, 4*inch])
    badges_table.setStyle(create_green_table_style())
    story.append(badges_table)

    story.append(Paragraph("9.2 Level System", styles['SubSectionHeader']))

    levels_data = [
        ["Level", "Points Range", "Perks"],
        ["Bronze", "0 - 100", "New member, basic access"],
        ["Silver", "101 - 500", "Active participant, community features"],
        ["Gold", "501 - 1,000", "Community leader, priority program access"],
        ["Platinum", "1,000+", "Impact champion, innovation funding eligibility"],
    ]
    levels_table = Table(levels_data, colWidths=[1.2*inch, 1.5*inch, 3.3*inch])
    levels_table.setStyle(create_table_style())
    story.append(levels_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("9.3 Rewards", styles['SubSectionHeader']))
    rewards = [
        "Points earned for all platform activities (courses, volunteering, job placement)",
        "Higher UBI tiers unlocked through active community participation",
        "Early access to new programs and special grants for top contributors",
        "Monthly spotlight recognition with bonus benefits (opt-in public leaderboards)",
    ]
    for r in rewards:
        story.append(Paragraph(f"\u2022 {r}", styles['BulletText']))

    # ==================== SECTION 10: GOVERNANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("10. GOVERNANCE &amp; TRANSPARENCY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp operates under a multi-layered governance model that combines direct "
        "democratic participation with expert oversight and DAO-enforced accountability.",
        styles['KoreBody']
    ))

    gov_data = [
        ["Governance Layer", "Mechanism", "Frequency"],
        ["User Council", "Elected citizen representatives", "Quarterly elections"],
        ["Advisory Board", "Subject matter experts (health, education, economics)", "Ongoing"],
        ["Kore Society DAO", "Multi-signature governance (7-of-13 for UBI, 5-of-9 for Health/Edu)", "On-demand"],
        ["Platform Development", "User voting on new features", "Monthly polls"],
        ["Resource Allocation", "Community budget participation", "Annual cycle"],
        ["Policy Changes", "Transparent proposal system with public comment", "As needed"],
    ]
    gov_table = Table(gov_data, colWidths=[1.5*inch, 2.5*inch, 2*inch])
    gov_table.setStyle(create_table_style())
    story.append(gov_table)

    story.append(Spacer(1, 0.1*inch))
    story.append(Paragraph("Transparency Commitments", styles['SubSectionHeader']))
    transparency = [
        "Monthly budget disclosures published on-chain",
        "Quarterly impact reports with verifiable outcome data",
        "Public development roadmap with milestone tracking",
        "Real-time fund flow visualization on public dashboard",
        "Annual third-party audits published in full",
    ]
    for t in transparency:
        story.append(Paragraph(f"\u2022 {t}", styles['BulletText']))

    # ==================== SECTION 11: SECURITY & COMPLIANCE ====================
    story.append(PageBreak())
    story.append(Paragraph("11. SECURITY, PRIVACY &amp; COMPLIANCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph("11.1 Data Security", styles['SubSectionHeader']))

    security_data = [
        ["Control", "Implementation"],
        ["Authentication", "KoreID + biometric verification + LICK HMAC-SHA256"],
        ["Encryption", "End-to-end encryption for all data in transit and at rest"],
        ["Privacy Proofs", "Zero-knowledge proofs for sensitive data verification"],
        ["Multi-Factor Auth", "Biometric + device + PIN for all financial operations"],
        ["Audit Trails", "Blockchain-anchored immutable records with 2555-day retention"],
    ]
    sec_table = Table(security_data, colWidths=[1.8*inch, 4.2*inch])
    sec_table.setStyle(create_table_style())
    story.append(sec_table)

    story.append(Paragraph("11.2 User Data Control", styles['SubSectionHeader']))
    data_rights = [
        "Granular privacy settings for each program and data type",
        "Full data portability (export all personal data at any time)",
        "Right to erasure (GDPR Article 17 compliant)",
        "Consent management with revocable permissions",
    ]
    for d in data_rights:
        story.append(Paragraph(f"\u2022 {d}", styles['BulletText']))

    story.append(Paragraph("11.3 Regulatory Compliance", styles['SubSectionHeader']))

    compliance_data = [
        ["Regulation", "Scope"],
        ["GDPR", "General Data Protection Regulation (EU)"],
        ["POPIA", "Protection of Personal Information Act (South Africa)"],
        ["HIPAA", "Health Insurance Portability and Accountability Act (medical data)"],
        ["FERPA", "Family Educational Rights and Privacy Act (education data)"],
        ["COPPA", "Children's Online Privacy Protection Act"],
        ["SOC 2 Type II", "Continuous monitoring and annual security audits"],
        ["ISO 27001", "Information security management certification"],
    ]
    comp_table = Table(compliance_data, colWidths=[1.5*inch, 4.5*inch])
    comp_table.setStyle(create_table_style())
    story.append(comp_table)

    # ==================== SECTION 12: IMPACT MEASUREMENT ====================
    story.append(PageBreak())
    story.append(Paragraph("12. IMPACT MEASUREMENT FRAMEWORK", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp tracks outcomes at three levels\u2014individual, community, and regional\u2014using "
        "verifiable on-chain data combined with AI-powered analytics.",
        styles['KoreBody']
    ))

    story.append(Paragraph("12.1 Individual Impact Metrics", styles['SubSectionHeader']))
    individual = [
        "Income progression (pre- and post-enrollment)",
        "Skills acquired and certifications earned",
        "Employment status and salary trajectory",
        "Health outcomes and preventive care utilization",
        "Educational attainment and course completion rates",
        "Community engagement score and volunteer hours",
    ]
    for i in individual:
        story.append(Paragraph(f"\u2022 {i}", styles['BulletText']))

    story.append(Paragraph("12.2 Community Impact Metrics", styles['SubSectionHeader']))
    community_metrics = [
        "Poverty reduction rate (target: 100% elimination in 5 years)",
        "Local employment rate and job creation",
        "Average income growth within participating communities",
        "Health indicators (disease prevalence, life expectancy)",
        "Educational enrollment and literacy rates",
        "Crime rate reduction (estimated 20-30%)",
    ]
    for cm in community_metrics:
        story.append(Paragraph(f"\u2022 {cm}", styles['BulletText']))

    story.append(Paragraph("12.3 Economic Multiplier Effects", styles['SubSectionHeader']))

    multiplier_data = [
        ["Indicator", "Projected Impact"],
        ["Consumer Spending Increase", "35-50%"],
        ["Local Business Growth", "25-40%"],
        ["Entrepreneurship Rate", "15-20% increase"],
        ["GDP Per Capita Growth", "8-12% annually"],
        ["Economic Diversity Index", "Significant improvement in 3-5 years"],
    ]
    mult_table = Table(multiplier_data, colWidths=[2.5*inch, 3.5*inch])
    mult_table.setStyle(create_green_table_style())
    story.append(mult_table)

    # ==================== SECTION 13: DEPLOYMENT ROADMAP ====================
    story.append(PageBreak())
    story.append(Paragraph("13. DEPLOYMENT ROADMAP", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    roadmap_data = [
        ["Phase", "Timeline", "Milestones"],
        ["Phase 1: Foundation", "Year 1", "KoreID enrollment, KoreUBI basic tier launch, mobile app release"],
        ["Phase 2: Health", "Year 1-2", "KoreHealth essential tier, provider network onboarding, claims automation"],
        ["Phase 3: Education", "Year 2", "KoreEdu enrollment, institutional partnerships, virtual classrooms"],
        ["Phase 4: Skills", "Year 2-3", "KoreSkills training marketplace, certification pathways, employer integration"],
        ["Phase 5: Full Integration", "Year 3", "All programs live, AI personalization, gamification system"],
        ["Phase 6: Scale", "Year 3-5", "Multi-country rollout, 100% coverage target, smart cities integration"],
    ]
    roadmap_table = Table(roadmap_data, colWidths=[1.5*inch, 1*inch, 3.5*inch])
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Pilot Regions", styles['SubSectionHeader']))
    story.append(Paragraph(
        "Initial deployment targets mining communities and urban centers in South Africa, "
        "Kenya, Ghana, and Nigeria, with expansion to Singapore, UAE, and European cities "
        "aligned with the KoreCities smart cities program.",
        styles['KoreBody']
    ))

    # ==================== SECTION 14: API REFERENCE ====================
    story.append(PageBreak())
    story.append(Paragraph("14. API REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph("14.1 KoreUp Core Endpoints", styles['SubSectionHeader']))

    api_data = [
        ["Endpoint", "Method", "Description"],
        ["/api/v1/user/register", "POST", "Unified registration for all programs"],
        ["/api/v1/dashboard/{koreId}", "GET", "Unified dashboard data"],
        ["/api/v1/programs/enroll", "POST", "Enroll in specific programs"],
        ["/api/v1/community/projects", "GET", "Browse community projects"],
        ["/api/v1/skills/courses", "GET", "Available training courses"],
        ["/api/v1/jobs/matches/{koreId}", "GET", "AI job matches for user"],
        ["/api/v1/impact/metrics/{koreId}", "GET", "Personal impact dashboard"],
        ["/api/v1/achievements/{koreId}", "GET", "Badges and achievements"],
    ]
    api_table = Table(api_data, colWidths=[2.5*inch, 0.8*inch, 2.7*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("14.2 Program-Specific Endpoints", styles['SubSectionHeader']))

    program_api_data = [
        ["Program", "Base URL", "Key Endpoints"],
        ["KoreUBI", "ubi.korenet.cloud", "/register, /eligibility/check, /payments/history, /tier/upgrade"],
        ["KoreHealth", "health.korenet.cloud", "/coverage/check, /claims/submit, /claims/status, /providers/enroll"],
        ["KoreEdu", "edu.korenet.cloud", "/enrollment/register, /bonds/education-plan, /payments/settle"],
    ]
    prog_api_table = Table(program_api_data, colWidths=[1.2*inch, 1.8*inch, 3*inch])
    prog_api_table.setStyle(create_table_style())
    story.append(prog_api_table)

    story.append(Spacer(1, 0.15*inch))
    story.append(Paragraph("14.3 Authentication", styles['SubSectionHeader']))
    story.append(Paragraph(
        "All KoreUp API requests require LICK HMAC-SHA256 authentication with JWT bearer "
        "tokens. Required headers:",
        styles['KoreBody']
    ))

    headers_data = [
        ["Header", "Required", "Description"],
        ["Authorization", "Yes", "Bearer JWT token"],
        ["x-lick-sig", "Yes", "LICK HMAC-SHA256 signature"],
        ["x-lick-ts", "Yes", "Request timestamp (Unix epoch)"],
        ["x-lick-variant", "Yes", "Security variant (any, uv, sovereign)"],
        ["x-sentinel-trace", "No", "Sentinel trace ID for monitoring"],
        ["idempotency-key", "No", "Idempotency key for payment operations"],
    ]
    headers_table = Table(headers_data, colWidths=[1.5*inch, 0.8*inch, 3.7*inch])
    headers_table.setStyle(create_table_style())
    story.append(headers_table)

    # ==================== SECTION 15: CONCLUSION ====================
    story.append(PageBreak())
    story.append(Paragraph("15. CONCLUSION", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))

    story.append(Paragraph(
        "KoreUp represents a fundamental reimagining of social welfare infrastructure. By "
        "unifying Universal Basic Income, healthcare, education, skills development, job "
        "matching, and community development into a single blockchain-verified platform, "
        "KoreUp eliminates the fragmentation, leakage, and opacity that have plagued social "
        "programs for decades.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "Built on the proven KoreNet financial infrastructure\u2014with its military-grade security, "
        "instant settlement, and multi-currency vault system\u2014KoreUp delivers real economic "
        "empowerment with full transparency and zero intermediaries. Every dollar is traceable. "
        "Every outcome is measurable. Every citizen has dignity.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        "With a combined annual budget of $6.88 billion backed by six independent revenue "
        "streams and surety bonds secured by precious metals, stable currencies, and carbon "
        "credits, KoreUp is not a vision\u2014it is an operational platform ready for deployment.",
        styles['KoreBody']
    ))

    story.append(Paragraph(
        '"One identity. One wallet. Every service. Total dignity. This is KoreUp."',
        styles['Quote']
    ))

    # ==================== FOOTER ====================
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("=" * 60, styles['KoreFooter']))
    story.append(Paragraph("Kore Collective (Pty) Ltd | Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("This document is confidential and intended for authorized recipients only.", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles['KoreFooter']))

    doc.build(story)
    return filename


if __name__ == "__main__":
    print("Generating KoreUp - Social & Economic Empowerment Platform Whitepaper...")
    filename = generate_koreup_whitepaper()
    print(f"Generated: {filename}")
