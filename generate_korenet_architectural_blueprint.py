#!/usr/bin/env python3
"""
Generate Kore Branded KoreNet Architectural Blueprint PDF
==========================================================
Creates a comprehensive KoreNet Architectural Blueprint document
with system design, deployment architecture, and infrastructure configuration.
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
    ListFlowable, ListItem, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_BLUEPRINT = colors.HexColor('#1565c0')
KORE_BLUEPRINT_DARK = colors.HexColor('#0d47a1')


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KoreTitle', parent=styles['Heading1'], fontSize=28, textColor=KORE_NAVY, spaceAfter=20, spaceBefore=30, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreSubtitle', parent=styles['Heading2'], fontSize=16, textColor=KORE_LIGHT_BLUE, spaceAfter=15, spaceBefore=10, alignment=TA_CENTER, fontName='Helvetica-Oblique'))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading2'], fontSize=16, textColor=KORE_NAVY, spaceAfter=12, spaceBefore=20, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubSectionHeader', parent=styles['Heading3'], fontSize=13, textColor=KORE_BLUE, spaceAfter=8, spaceBefore=15, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreBody', parent=styles['Normal'], fontSize=11, textColor=colors.black, spaceAfter=10, spaceBefore=5, alignment=TA_JUSTIFY, leading=16))
    styles.add(ParagraphStyle(name='BulletText', parent=styles['Normal'], fontSize=10, textColor=colors.black, spaceAfter=5, leftIndent=20, leading=14))
    styles.add(ParagraphStyle(name='KoreFooter', parent=styles['Normal'], fontSize=8, textColor=KORE_GRAY, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Quote', parent=styles['Normal'], fontSize=11, textColor=KORE_GRAY, fontName='Helvetica-Oblique', leftIndent=30, rightIndent=30, spaceAfter=15, spaceBefore=15))
    styles.add(ParagraphStyle(name='CodeBlock', parent=styles['Normal'], fontName='Courier', fontSize=9, textColor=KORE_NAVY, backColor=colors.HexColor('#f7fafc'), spaceAfter=10, spaceBefore=10, leftIndent=10, rightIndent=10))
    styles.add(ParagraphStyle(name='CellText', parent=styles['Normal'], fontSize=9, leading=12, wordWrap='CJK'))
    return styles



def wrap_cells(data, styles):
    cell_style = styles['CellText']
    result = [data[0]]
    for row in data[1:]:
        wrapped = []
        for cell in row:
            text = str(cell).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            wrapped.append(Paragraph(text, cell_style))
        result.append(wrapped)
    return result


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def create_blueprint_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BLUEPRINT_DARK), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#e3f2fd')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#90caf9')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ])


def generate_korenet_architectural_blueprint():
    filename = str(OUTPUT_DIR / f"KORE_KORENET_ARCHITECTURAL_BLUEPRINT_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreNet Architectural Blueprint", styles['KoreTitle']))
    story.append(Paragraph("Comprehensive System Design &amp; Infrastructure Reference", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("THE DEFINITIVE TECHNICAL ARCHITECTURE REFERENCE", styles['SectionHeader']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Architectural Blueprint Document", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Architecture Overview", "3"), ("2. System Context &amp; Boundaries", "5"),
        ("3. Container Architecture", "7"), ("4. Kubernetes Infrastructure", "9"),
        ("5. Network Architecture", "11"), ("6. Data Architecture", "13"),
        ("7. Security Architecture", "15"), ("8. Integration Architecture", "17"),
        ("9. API Architecture", "19"), ("10. Event-Driven Architecture", "21"),
        ("11. CI/CD Pipeline Architecture", "23"), ("12. Monitoring &amp; Observability", "25"),
        ("13. Disaster Recovery Architecture", "27"), ("14. Capacity &amp; Scaling", "29"),
        ("15. Architecture Decision Records", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    # Section 1
    story.append(PageBreak())
    story.append(Paragraph("1. ARCHITECTURE OVERVIEW", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "This Architectural Blueprint provides the definitive technical reference for the "
        "KoreNet global financial infrastructure platform. It documents the system design, "
        "deployment architecture, infrastructure configuration, and key architectural decisions "
        "that shape the KoreNet v77.7.7 platform.",
        styles['KoreBody']))
    story.append(Paragraph(
        "KoreNet is organized as a cloud-native, microservice-based platform deployed on Azure "
        "Kubernetes Service (AKS) with 70+ active services organized across the KoreISO SuperPak "
        "6-layer architecture. The system processes 100,000+ TPS with T+0 settlement across 7+ "
        "payment rails, secured by quantum-resistant cryptography.",
        styles['KoreBody']))

    overview_data = [
        ["Attribute", "Value"],
        ["Architecture Style", "Cloud-native microservices with event-driven patterns"],
        ["Orchestration", "Kubernetes (AKS) with KoreOrchestrator workflow engine"],
        ["Communication", "gRPC (inter-service), REST (external), AMQP (events)"],
        ["Data Strategy", "Polyglot persistence (SQL Server, Redis, Azure Blob)"],
        ["Security Model", "Zero-trust with quantum-resistant encryption"],
        ["Deployment Model", "Multi-region active-passive with automatic failover"],
        ["Monitoring", "Prometheus + Grafana + KorePulse (custom)"],
        ["CI/CD", "GitHub Actions + ArgoCD (GitOps)"],
        ["Version", "77.7.7"],
    ]
    overview_table = Table(wrap_cells(overview_data, styles), colWidths=[2.2*inch, 3.8*inch])
    overview_table.setStyle(create_table_style())
    story.append(overview_table)

    # Section 2
    story.append(PageBreak())
    story.append(Paragraph("2. SYSTEM CONTEXT &amp; BOUNDARIES", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "KoreNet operates at the intersection of traditional banking, blockchain networks, "
        "and regulatory systems. The system boundary encompasses all internal services while "
        "interfacing with external systems through well-defined integration points.",
        styles['KoreBody']))

    story.append(Paragraph("2.1 External System Integrations", styles['SubSectionHeader']))
    external_data = [
        ["External System", "Integration Type", "Protocol"],
        ["SWIFT Network", "Payment messaging", "MT103, PACS008 (ISO 20022)"],
        ["SEPA", "EU payment rail", "ISO 20022 via bank partners"],
        ["FEDWIRE / ACH", "US payment rails", "Fed connection via bank partner"],
        ["Blockchain Networks", "BTC, ETH, TRON, BSC, Polygon", "Node RPC + KoreBridge"],
        ["Investec", "Primary banking partner", "API + direct settlement"],
        ["Compliance Providers", "KYC/AML/Sanctions screening", "REST APIs"],
        ["Azure Cloud", "Infrastructure provider", "AKS, Key Vault, Blob, SQL"],
        ["Card Networks", "Visa, Mastercard, UnionPay", "ISO 8583 / card processor API"],
    ]
    external_table = Table(wrap_cells(external_data, styles), colWidths=[1.5*inch, 2*inch, 2.5*inch])
    external_table.setStyle(create_blueprint_table_style())
    story.append(external_table)

    # Section 3
    story.append(PageBreak())
    story.append(Paragraph("3. CONTAINER ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "All KoreNet services are containerized using Docker and deployed as Kubernetes pods "
        "on Azure Kubernetes Service. Each service follows a standardized container architecture.",
        styles['KoreBody']))

    container_data = [
        ["Component", "Image Registry", "Base Image"],
        ["API Services (.NET)", "korenetsacr.azurecr.io", "mcr.microsoft.com/dotnet/aspnet:8.0"],
        ["Node.js Services", "korenetsacr.azurecr.io", "node:20-alpine"],
        ["Python Services", "korenetsacr.azurecr.io", "python:3.11-slim"],
        ["gRPC Services", "korenetsacr.azurecr.io", "mcr.microsoft.com/dotnet/aspnet:8.0"],
        ["AI/ML Services", "korenetsacr.azurecr.io", "nvidia/cuda:12.2-runtime"],
    ]
    container_table = Table(wrap_cells(container_data, styles), colWidths=[1.5*inch, 2.2*inch, 2.3*inch])
    container_table.setStyle(create_table_style())
    story.append(container_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("3.1 Container Standards", styles['SubSectionHeader']))
    standards = [
        "Health Endpoints: Every container exposes /health (liveness) and /ready (readiness) endpoints",
        "Resource Limits: CPU and memory limits are enforced on all pods via Kubernetes resource quotas",
        "Security Context: Containers run as non-root with read-only filesystem where possible",
        "Logging: Structured JSON logging to stdout, collected by Fluentd and forwarded to Azure Monitor",
        "Configuration: Environment-specific config via Kubernetes ConfigMaps and Secrets",
    ]
    for s in standards:
        story.append(Paragraph(f"\u2022 {s}", styles['BulletText']))

    # Section 4
    story.append(PageBreak())
    story.append(Paragraph("4. KUBERNETES INFRASTRUCTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    k8s_data = [
        ["Parameter", "Value"],
        ["Cluster Name", "akskoreneet"],
        ["Resource Group", "korenetprod"],
        ["Kubernetes Version", "1.28.x (auto-upgrade enabled)"],
        ["Node Pools", "system (3 nodes), user (5-20 auto-scale), gpu (2 nodes)"],
        ["Namespace", "default (primary), monitoring, ingress-nginx"],
        ["Ingress Controller", "NGINX Ingress with TLS termination"],
        ["Service Mesh", "KoreMesh (custom) with Istio sidecar injection"],
        ["Storage", "Azure Managed Disks (Premium SSD) + Azure Files"],
        ["DNS", "Azure DNS with external-dns controller"],
    ]
    k8s_table = Table(wrap_cells(k8s_data, styles), colWidths=[2.2*inch, 3.8*inch])
    k8s_table.setStyle(create_blueprint_table_style())
    story.append(k8s_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("4.1 Standard Deployment Specification", styles['SubSectionHeader']))
    deploy_spec_data = [
        ["Parameter", "Default", "Override"],
        ["Replicas", "3", "1-15 (per service HPA)"],
        ["Port", "80", "50051 (gRPC services)"],
        ["Liveness Probe", "/health (10s interval)", "Configurable per service"],
        ["Readiness Probe", "/ready (5s interval)", "Configurable per service"],
        ["CPU Request/Limit", "100m / 500m", "Per service requirement"],
        ["Memory Request/Limit", "256Mi / 1Gi", "Per service requirement"],
        ["HPA Min/Max", "3 / 10", "Per service scaling profile"],
        ["HPA Target CPU", "70%", "Configurable per service"],
    ]
    deploy_spec_table = Table(wrap_cells(deploy_spec_data, styles), colWidths=[1.5*inch, 2.2*inch, 2.3*inch])
    deploy_spec_table.setStyle(create_table_style())
    story.append(deploy_spec_table)

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. NETWORK ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    network_data = [
        ["Network Layer", "Technology", "Purpose"],
        ["External Ingress", "NGINX Ingress + Azure Front Door", "TLS termination, WAF, load balancing"],
        ["Service Mesh", "KoreMesh + Istio", "mTLS, traffic management, observability"],
        ["Inter-Service", "ClusterIP + gRPC", "Internal service-to-service communication"],
        ["Global Mesh", "KoreMesh infinity topology", "Cross-region, cross-cluster connectivity"],
        ["Secure Tunnel", "KoreTunnel (gRPC:50051)", "Quantum-encrypted cross-network tunnels"],
        ["External APIs", "Azure API Management", "Rate limiting, API key management, analytics"],
    ]
    network_table = Table(wrap_cells(network_data, styles), colWidths=[1.3*inch, 2.2*inch, 2.5*inch])
    network_table.setStyle(create_blueprint_table_style())
    story.append(network_table)

    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("5.1 DNS &amp; Ingress Mapping", styles['SubSectionHeader']))
    dns_data = [
        ["Hostname", "Service", "Port"],
        ["api.korenet.cloud", "korenet-api", "443 (HTTPS)"],
        ["vault.korenet.cloud", "korevault", "443 (HTTPS)"],
        ["router.korenet.cloud", "korerouter", "50051 (gRPC)"],
        ["pay.korenet.cloud", "korepay", "443 (HTTPS)"],
        ["mesh.korenet.cloud", "koremesh", "443 (HTTPS)"],
        ["pulse.korenet.cloud", "korepulse", "443 (HTTPS)"],
        ["one.korenet.cloud", "onekore", "443 (HTTPS)"],
        ["sandbox-api.korenet.cloud", "sandbox-api", "443 (HTTPS)"],
    ]
    dns_table = Table(wrap_cells(dns_data, styles), colWidths=[2.2*inch, 1.8*inch, 2*inch])
    dns_table.setStyle(create_table_style())
    story.append(dns_table)

    # Section 6
    story.append(PageBreak())
    story.append(Paragraph("6. DATA ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    data_data = [
        ["Data Store", "Technology", "Purpose", "Encryption"],
        ["Primary DB", "Azure SQL Server", "Transaction, user, and config data", "TDE + AES-256"],
        ["Cache", "Redis Cluster", "Session, rate limit, real-time data", "In-transit TLS"],
        ["Message Queue", "RabbitMQ", "Event bus, async processing", "TLS + AMQP"],
        ["Time-Series", "Prometheus TSDB", "Metrics and monitoring data", "Disk encryption"],
        ["Blob Storage", "Azure Blob Storage", "Documents, PDFs, large objects", "SSE + AES-256"],
        ["Key Store", "Azure Key Vault", "Secrets, certificates, encryption keys", "HSM-backed"],
        ["Audit Ledger", "KoreChain (custom)", "Immutable audit trail", "SHA-256 + proof-of-work"],
    ]
    data_table = Table(wrap_cells(data_data, styles), colWidths=[1.1*inch, 1.3*inch, 2.1*inch, 1.5*inch])
    data_table.setStyle(create_blueprint_table_style())
    story.append(data_table)

    # Section 7
    story.append(PageBreak())
    story.append(Paragraph("7. SECURITY ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    security_data = [
        ["Security Domain", "Implementation"],
        ["Authentication", "LICK HMAC-SHA256 (service-to-service), JWT (user), OAuth2 (external)"],
        ["Authorization", "RBAC with 6 access levels, per-resource policies"],
        ["Encryption (Transit)", "TLS 1.3 + CRYSTALS-Kyber-1024 (quantum-resistant)"],
        ["Encryption (Rest)", "AES-256-GCM with Azure Key Vault managed keys"],
        ["Key Management", "Azure Key Vault + HSM, root rotation: 90 days, tx: 24 hours"],
        ["Network Security", "NSGs, Network Policies, KoreMesh mTLS, WAF"],
        ["Secret Management", "Azure Key Vault, no secrets in code/config"],
        ["Vulnerability Mgmt", "Trivy container scanning, Dependabot, SAST/DAST"],
        ["Zero Trust", "Every request authenticated and authorized, no implicit trust"],
        ["Compliance", "SOX, PCI-DSS Level 1, ISO27001, GDPR, CCPA, Basel III"],
    ]
    security_table = Table(wrap_cells(security_data, styles), colWidths=[1.5*inch, 4.5*inch])
    security_table.setStyle(create_table_style())
    story.append(security_table)

    # Section 8
    story.append(PageBreak())
    story.append(Paragraph("8. INTEGRATION ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    integration_data = [
        ["Pattern", "Technology", "Use Case"],
        ["Synchronous API", "REST over HTTPS", "External client API calls"],
        ["High-Performance RPC", "gRPC over HTTP/2", "Inter-service calls (KoreRouter, KoreTunnel)"],
        ["Async Messaging", "RabbitMQ (AMQP)", "Event-driven workflows, decoupled processing"],
        ["Real-Time Push", "SignalR (WebSocket)", "Live dashboard updates, notifications"],
        ["Batch Processing", "Scheduled jobs", "Reconciliation, reporting, batch payments"],
        ["Webhook", "HTTP POST callbacks", "External partner event notifications"],
        ["File Transfer", "Azure Blob + SFTP", "Large file exchange with banking partners"],
    ]
    integration_table = Table(wrap_cells(integration_data, styles), colWidths=[1.5*inch, 1.8*inch, 2.7*inch])
    integration_table.setStyle(create_blueprint_table_style())
    story.append(integration_table)

    # Section 9
    story.append(PageBreak())
    story.append(Paragraph("9. API ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    api_data = [
        ["API Attribute", "Standard"],
        ["API Style", "RESTful with resource-oriented URLs"],
        ["Versioning", "URL-based (/api/v1/, /api/v2/)"],
        ["Authentication", "Bearer JWT + LICK HMAC-SHA256"],
        ["Rate Limiting", "Per-client configurable (default: 1000 req/min)"],
        ["Pagination", "Cursor-based with limit parameter"],
        ["Error Format", "RFC 7807 Problem Details for HTTP APIs"],
        ["Documentation", "OpenAPI 3.0 + Swagger UI"],
        ["Content Type", "application/json (default), application/xml (optional)"],
        ["CORS", "Configurable per-origin with preflight caching"],
        ["Idempotency", "Idempotency-Key header for POST requests"],
    ]
    api_table = Table(wrap_cells(api_data, styles), colWidths=[1.8*inch, 4.2*inch])
    api_table.setStyle(create_table_style())
    story.append(api_table)

    # Section 10
    story.append(PageBreak())
    story.append(Paragraph("10. EVENT-DRIVEN ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    event_data = [
        ["Event Category", "Queue/Exchange", "Publishers", "Consumers"],
        ["Payment Events", "payment.events", "KorePay, KorePayX", "Settlement, Compliance, KoreChain"],
        ["Settlement Events", "settlement.events", "Settlement", "Treasury, Reconciliation, KoreChain"],
        ["Identity Events", "identity.events", "KoreID, KorePassport", "Compliance, KoreChain"],
        ["Security Events", "security.events", "Sentinel, KoreGuard", "KoreChain, Admin, Alerts"],
        ["Health Events", "health.events", "KorePulse", "KoreDoctor, Alerts, OneKore"],
        ["Compliance Events", "compliance.events", "Compliance", "KoreChain, KoreNation, Governance"],
    ]
    event_table = Table(wrap_cells(event_data, styles), colWidths=[1.2*inch, 1.3*inch, 1.5*inch, 2*inch])
    event_table.setStyle(create_blueprint_table_style())
    story.append(event_table)

    # Section 11
    story.append(PageBreak())
    story.append(Paragraph("11. CI/CD PIPELINE ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    cicd_data = [
        ["Stage", "Tool", "Actions"],
        ["Source", "GitHub", "Branch protection, PR reviews, code owners"],
        ["Build", "GitHub Actions", "Docker build, unit tests, SAST scanning"],
        ["Security Scan", "Trivy + Dependabot", "Container vulnerability scanning, dependency audit"],
        ["Test", "GitHub Actions", "Integration tests, API contract tests"],
        ["Package", "Docker + ACR", "Push to korenetsacr.azurecr.io"],
        ["Deploy (Staging)", "ArgoCD", "GitOps deploy to staging cluster"],
        ["Validate", "Automated smoke tests", "Health checks, critical path validation"],
        ["Deploy (Production)", "ArgoCD", "GitOps deploy with canary/blue-green"],
        ["Monitor", "KorePulse + Grafana", "Post-deploy health monitoring, auto-rollback"],
    ]
    cicd_table = Table(wrap_cells(cicd_data, styles), colWidths=[1.2*inch, 1.5*inch, 3.3*inch])
    cicd_table.setStyle(create_table_style())
    story.append(cicd_table)

    # Section 12
    story.append(PageBreak())
    story.append(Paragraph("12. MONITORING &amp; OBSERVABILITY", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    monitoring_data = [
        ["Pillar", "Technology", "Coverage"],
        ["Metrics", "Prometheus + Grafana", "Infrastructure + application + business metrics"],
        ["Logging", "Fluentd + Azure Monitor", "Structured JSON logs from all services"],
        ["Tracing", "Hummingbird + Jaeger", "Distributed tracing across all services"],
        ["Health", "KorePulse (custom)", "Real-time health with AI anomaly detection"],
        ["Alerting", "KorePulse + PagerDuty", "Multi-tier alerting with auto-escalation"],
        ["Dashboards", "Grafana + OneKore", "Role-based dashboards for all stakeholders"],
    ]
    monitoring_table = Table(wrap_cells(monitoring_data, styles), colWidths=[1.2*inch, 2*inch, 2.8*inch])
    monitoring_table.setStyle(create_blueprint_table_style())
    story.append(monitoring_table)

    # Section 13
    story.append(PageBreak())
    story.append(Paragraph("13. DISASTER RECOVERY ARCHITECTURE", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    dr_data = [
        ["Parameter", "Value"],
        ["Recovery Time Objective (RTO)", "15 minutes"],
        ["Recovery Point Objective (RPO)", "1 minute"],
        ["Failover Chain", "DE (Frankfurt) > CH (Zurich) > US (Virginia) > SG (Singapore)"],
        ["Data Replication", "Synchronous within region, async cross-region"],
        ["Backup Schedule", "Continuous (WAL streaming) + daily full backup"],
        ["Backup Retention", "30 days (daily) + 12 months (monthly) + 7 years (annual)"],
        ["Failover Trigger", "Automatic on health check failure (3 consecutive)"],
        ["Failover Test", "Monthly automated DR drill"],
        ["Communication", "StatusPage + PagerDuty + internal Teams"],
    ]
    dr_table = Table(wrap_cells(dr_data, styles), colWidths=[2.2*inch, 3.8*inch])
    dr_table.setStyle(create_table_style())
    story.append(dr_table)

    # Section 14
    story.append(PageBreak())
    story.append(Paragraph("14. CAPACITY &amp; SCALING", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    capacity_data = [
        ["Resource", "Current", "Max (Auto-Scale)", "Scaling Trigger"],
        ["API Pods", "5 per service", "15 per service", "CPU &gt;70% or latency &gt;200ms"],
        ["Worker Pods", "3 per service", "10 per service", "Queue depth &gt;1000"],
        ["Database DTUs", "S3 (100 DTU)", "P6 (1000 DTU)", "DTU utilization &gt;80%"],
        ["Redis Nodes", "3 (cluster)", "6 (cluster)", "Memory utilization &gt;75%"],
        ["RabbitMQ Nodes", "3 (cluster)", "5 (cluster)", "Queue depth &gt;10,000"],
        ["AKS Nodes", "5 (user pool)", "20 (user pool)", "CPU/memory pressure"],
        ["GPU Nodes", "2 (AI pool)", "4 (AI pool)", "GPU utilization &gt;80%"],
    ]
    capacity_table = Table(wrap_cells(capacity_data, styles), colWidths=[1.2*inch, 1.2*inch, 1.3*inch, 2.3*inch])
    capacity_table.setStyle(create_blueprint_table_style())
    story.append(capacity_table)

    # Section 15
    story.append(PageBreak())
    story.append(Paragraph("15. ARCHITECTURE DECISION RECORDS", styles['SectionHeader']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(
        "Key architectural decisions that shape the KoreNet platform are documented as "
        "Architecture Decision Records (ADRs) for future reference and governance.",
        styles['KoreBody']))
    adr_data = [
        ["ADR", "Decision", "Rationale"],
        ["ADR-001", "6-layer KoreISO architecture", "Clear separation of concerns for 180+ services"],
        ["ADR-002", "Kubernetes on AKS", "Managed K8s with Azure ecosystem integration"],
        ["ADR-003", "gRPC for inter-service", "Performance-critical routing requires binary protocol"],
        ["ADR-004", "CRYSTALS-Kyber-1024", "Quantum-resistant encryption for future-proofing"],
        ["ADR-005", "Event-driven with RabbitMQ", "Loose coupling for financial event processing"],
        ["ADR-006", "GitOps with ArgoCD", "Declarative, auditable deployment pipeline"],
        ["ADR-007", "Custom KoreMesh vs Istio only", "Financial network requirements exceed Istio capabilities"],
        ["ADR-008", "KoreChain audit ledger", "Blockchain-like immutability for compliance evidence"],
        ["ADR-009", "Multi-region active-passive", "DR with &lt;15 min RTO, &lt;1 min RPO"],
        ["ADR-010", "Polyglot persistence", "Right database for each workload type"],
    ]
    adr_table = Table(wrap_cells(adr_data, styles), colWidths=[0.8*inch, 2*inch, 3.2*inch])
    adr_table.setStyle(create_table_style())
    story.append(adr_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_korenet_architectural_blueprint()
