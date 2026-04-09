#!/usr/bin/env python3
"""
Generate Kore Branded KoreOps Whitepaper PDF
==============================================
Creates a comprehensive KoreOps - Operations Management Platform whitepaper.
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
KORE_OPS_SLATE = colors.HexColor('#334155')
KORE_OPS_DARK = colors.HexColor('#0f172a')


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
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def create_slate_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_OPS_SLATE), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f1f5f9')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#94a3b8')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_koreops_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_KOREOPS_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("KoreOps", styles['KoreTitle']))
    story.append(Paragraph("Operations Management, CI/CD &amp; Infrastructure Orchestration Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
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
        ("1. Executive Summary", "3"), ("2. Operations Management Challenge", "5"),
        ("3. KoreOps Architecture", "7"), ("4. CI/CD Pipeline Management", "9"),
        ("5. Infrastructure as Code (IaC)", "11"), ("6. Kubernetes Orchestration", "13"),
        ("7. Deployment Strategies", "15"), ("8. Configuration Management", "17"),
        ("9. Secret &amp; Certificate Management", "19"), ("10. Observability Stack", "21"),
        ("11. Runbook Automation", "23"), ("12. Capacity Planning &amp; Scaling", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Integration with KoreNet", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections = [
        ("1. EXECUTIVE SUMMARY",
         "KoreOps is the operations management platform powering the deployment, configuration, monitoring, "
         "and lifecycle management of 180+ KoreNet services across global infrastructure. It provides "
         "CI/CD pipeline management, Kubernetes orchestration, Infrastructure as Code, secret management, "
         "and runbook automation\u2014ensuring reliable, secure, and repeatable operations at scale.",
         [["Metric", "Value"],
          ["Services Managed", "180+ across the KoreNet ecosystem"],
          ["CI/CD Pipelines", "200+ automated build and deploy pipelines"],
          ["Kubernetes Clusters", "Multi-region K8s clusters across 5+ regions"],
          ["Deployment Frequency", "100+ deployments per day"],
          ["Configuration Items", "10,000+ managed configuration parameters"],
          ["Secret Management", "5,000+ secrets with automated rotation"],
          ["Infrastructure as Code", "100% IaC coverage with Terraform/Pulumi"],
          ["MTTR", "< 5 minutes for automated rollback"]], "slate"),
        ("2. OPERATIONS MANAGEMENT CHALLENGE",
         "Operating 180+ financial services across global infrastructure requires extreme rigor in "
         "deployment, configuration, and change management. Financial regulations demand auditability, "
         "reproducibility, and security at every operational step.",
         [["Challenge", "Risk", "KoreOps Solution"],
          ["Deployment Complexity", "180+ services with interdependencies", "Automated dependency-aware deploys"],
          ["Configuration Drift", "Manual changes causing inconsistency", "GitOps with drift detection"],
          ["Secret Sprawl", "Secrets scattered across systems", "Centralized vault-backed management"],
          ["Compliance", "Auditable change history required", "Full audit trail for every change"],
          ["Scale", "Multi-region, multi-cloud infrastructure", "IaC with multi-cloud abstraction"],
          ["Recovery", "Rapid rollback on failed deployments", "Automated canary with instant rollback"]], "table"),
        ("3. KOREOPS ARCHITECTURE",
         "KoreOps implements a GitOps-driven architecture where all infrastructure and application "
         "configuration is version-controlled and automatically reconciled.",
         [["Component", "Function", "Technology"],
          ["Pipeline Engine", "CI/CD pipeline orchestration", "GitHub Actions + ArgoCD"],
          ["IaC Engine", "Infrastructure provisioning and management", "Terraform + Pulumi"],
          ["K8s Controller", "Kubernetes cluster management", "ArgoCD + Helm"],
          ["Config Manager", "Configuration management and distribution", "Consul + Vault"],
          ["Secret Manager", "Secret storage and rotation", "HashiCorp Vault + KoreVault"],
          ["Runbook Engine", "Automated operational procedures", "Rundeck + custom engine"]], "slate"),
        ("4. CI/CD PIPELINE MANAGEMENT",
         "KoreOps manages 200+ CI/CD pipelines with automated testing, security scanning, and "
         "progressive delivery for all KoreNet services.",
         [["Pipeline Stage", "Activity", "Gate"],
          ["Source", "Code commit triggers pipeline", "Branch protection rules"],
          ["Build", "Compile, package, container image build", "Build success"],
          ["Test", "Unit tests, integration tests, E2E tests", "95%+ test pass rate"],
          ["Security Scan", "SAST, DAST, dependency scanning, container scan", "No critical vulnerabilities"],
          ["Staging Deploy", "Deploy to staging environment", "Staging health checks"],
          ["Production Deploy", "Canary -> progressive -> full rollout", "Health metrics within SLA"]], "table"),
        ("5. INFRASTRUCTURE AS CODE (IaC)",
         "All KoreNet infrastructure is defined in code with version control, peer review, and "
         "automated provisioning. No manual infrastructure changes are permitted.",
         [["IaC Layer", "Scope", "Tool"],
          ["Cloud Infrastructure", "VPCs, subnets, load balancers, databases", "Terraform"],
          ["Kubernetes", "Clusters, node pools, networking", "Pulumi + Terraform"],
          ["Application", "Deployments, services, ingress, config maps", "Helm + Kustomize"],
          ["Monitoring", "Dashboards, alerts, SLO definitions", "Terraform + Jsonnet"],
          ["Security", "WAF rules, security groups, IAM policies", "Terraform"],
          ["DNS &amp; CDN", "DNS records, CDN configuration", "Terraform"]], "slate"),
        ("6. KUBERNETES ORCHESTRATION",
         "KoreOps manages multi-region Kubernetes clusters that host all KoreNet services with "
         "namespace isolation, resource quotas, and network policies.",
         [["K8s Feature", "Configuration", "Purpose"],
          ["Namespaces", "Per-service namespace isolation", "Security boundary"],
          ["Resource Quotas", "CPU/memory limits per namespace", "Resource control"],
          ["Network Policies", "Service-to-service network rules", "Network security"],
          ["Pod Security", "Pod security standards enforcement", "Container security"],
          ["Autoscaling", "HPA and VPA for dynamic scaling", "Capacity management"],
          ["Service Mesh", "Istio service mesh for mTLS and observability", "Zero-trust networking"]], "table"),
        ("7. DEPLOYMENT STRATEGIES",
         "KoreOps supports multiple deployment strategies to minimize risk and enable rapid rollback.",
         [["Strategy", "Description", "Use Case"],
          ["Canary", "Route 5% traffic to new version, validate, then roll out", "Standard deployments"],
          ["Blue-Green", "Deploy new version alongside old, switch traffic atomically", "Major releases"],
          ["Rolling", "Gradually replace old pods with new pods", "Stateless services"],
          ["Feature Flags", "Deploy code dark, enable features gradually", "Feature releases"],
          ["A/B Testing", "Route traffic based on user segments", "UX experiments"],
          ["Instant Rollback", "Revert to previous version in < 30 seconds", "Failed deployments"]], "slate"),
        ("8. CONFIGURATION MANAGEMENT",
         "All configuration is managed through GitOps with environment-specific overlays and "
         "drift detection.",
         [["Config Feature", "Description", "Enforcement"],
          ["GitOps", "All config in Git, auto-reconcile to clusters", "Continuous reconciliation"],
          ["Environment Overlay", "Base config + environment-specific overrides", "Kustomize overlays"],
          ["Drift Detection", "Detect and alert on manual config changes", "Periodic reconciliation"],
          ["Validation", "Pre-apply config validation against schemas", "Admission webhooks"],
          ["Audit Trail", "Full history of every config change", "Git commit history"],
          ["Rollback", "Instant config rollback via Git revert", "GitOps automation"]], "table"),
        ("9. SECRET &amp; CERTIFICATE MANAGEMENT",
         "KoreOps integrates with HashiCorp Vault and KoreVault for centralized secret management "
         "with automated rotation and access audit.",
         [["Secret Type", "Storage", "Rotation"],
          ["API Keys", "HashiCorp Vault", "90-day automated rotation"],
          ["Database Credentials", "HashiCorp Vault + dynamic secrets", "Per-session dynamic credentials"],
          ["TLS Certificates", "Cert-Manager + Let's Encrypt", "Auto-renewal 30 days before expiry"],
          ["Encryption Keys", "KoreVault HSM", "Annual rotation with key versioning"],
          ["Service Tokens", "Vault transit engine", "Per-deployment rotation"],
          ["SSH Keys", "Vault SSH engine", "Short-lived signed certificates"]], "slate"),
        ("10. OBSERVABILITY STACK",
         "KoreOps provides a comprehensive observability stack for metrics, logs, traces, and "
         "profiling across all services.",
         [["Pillar", "Tool", "Data"],
          ["Metrics", "Prometheus + Thanos", "Time-series metrics from all services"],
          ["Logs", "Elasticsearch + Fluentd + Kibana", "Centralized log aggregation"],
          ["Traces", "Jaeger + OpenTelemetry", "Distributed request tracing"],
          ["Profiling", "Pyroscope + pprof", "Continuous CPU and memory profiling"],
          ["Dashboards", "Grafana", "Unified visualization for all telemetry"],
          ["Alerting", "Alertmanager + Watchdog", "Multi-channel alert routing"]], "table"),
        ("11. RUNBOOK AUTOMATION",
         "KoreOps includes 100+ automated runbooks for common operational procedures, reducing "
         "mean time to recovery and eliminating human error in routine operations.",
         [["Runbook Category", "Examples", "Automation Level"],
          ["Incident Response", "Service restart, traffic reroute, rollback", "Fully automated"],
          ["Scaling", "Scale up/down, node addition, pool resize", "Semi-automated"],
          ["Maintenance", "Database maintenance, log rotation, cleanup", "Fully automated"],
          ["Security", "Certificate renewal, key rotation, patch application", "Semi-automated"],
          ["Compliance", "Audit log collection, compliance report generation", "Fully automated"],
          ["Disaster Recovery", "Failover, backup restore, data recovery", "Semi-automated"]], "slate"),
        ("12. CAPACITY PLANNING &amp; SCALING",
         "KoreOps uses historical data and ML-based forecasting to predict capacity needs and "
         "automatically scale infrastructure ahead of demand.",
         [["Scaling Feature", "Trigger", "Action"],
          ["Horizontal Pod Autoscaler", "CPU/memory threshold exceeded", "Add pods"],
          ["Vertical Pod Autoscaler", "Resource requests mismatched", "Adjust pod resources"],
          ["Cluster Autoscaler", "Pending pods due to insufficient nodes", "Add nodes"],
          ["Predictive Scaling", "ML-predicted traffic increase", "Pre-scale before peak"],
          ["Event-Based Scaling", "Known event (month-end, market open)", "Scheduled scale-up"],
          ["Cost Optimization", "Underutilized resources detected", "Rightsize + spot instances"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "KoreOps APIs for deployment, configuration, and operational management.",
         [["Endpoint", "Method", "Description"],
          ["/api/ops/deployments", "GET", "List all deployments and status"],
          ["/api/ops/deployments/{id}/rollback", "POST", "Rollback deployment to previous version"],
          ["/api/ops/pipelines", "GET", "List CI/CD pipeline status"],
          ["/api/ops/config/{service}", "GET", "Get service configuration"],
          ["/api/ops/secrets/{service}/rotate", "POST", "Trigger secret rotation"],
          ["/api/ops/runbooks/{id}/execute", "POST", "Execute runbook"],
          ["/api/ops/capacity/forecast", "GET", "Get capacity forecast"],
          ["/api/ops/health", "GET", "Get KoreOps system health"]], "slate"),
        ("14. INTEGRATION WITH KORENET",
         "KoreOps manages the operational lifecycle of every KoreNet service.",
         [["Service", "KoreOps Coverage", "Deployment Strategy"],
          ["KoreSettlement", "CI/CD, config, secrets, monitoring", "Canary with strict SLA gates"],
          ["KoreVault", "HSM config, key management, secure deploy", "Blue-green with manual approval"],
          ["KoreBridge", "Multi-chain deploy, validator management", "Canary per chain"],
          ["KoreLedger", "Database migrations, ledger config", "Rolling with migration gate"],
          ["All 180+ Services", "Full CI/CD lifecycle management", "Strategy per service tier"],
          ["Infrastructure", "Cloud, K8s, networking, storage", "IaC with plan review"]], "table"),
    ]

    for title, body, table_data, style_type in sections:
        story.append(PageBreak())
        story.append(KeepTogether([
            Paragraph(title, styles['SectionHeader']),
            Spacer(1, 0.2*inch),
            Paragraph(body, styles['KoreBody']),
        ]))
        ncols = len(table_data[0])
        if ncols == 2:
            cw = [2.5*inch, 3.5*inch]
        else:
            cw = [2*inch, 2*inch, 2*inch]
        ts = create_slate_table_style() if style_type == "slate" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "KoreOps delivers the operational excellence platform that manages the deployment, "
            "configuration, and lifecycle of 180+ KoreNet services. By implementing GitOps, "
            "IaC, automated pipelines, and runbook automation, KoreOps ensures that every "
            "operational change is auditable, repeatable, and secure.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "AI-powered deployment risk assessment"],
        ["Phase 2", "Q2 2026", "Autonomous incident remediation with ML"],
        ["Phase 3", "Q3 2026", "Multi-cloud abstraction with portable workloads"],
        ["Phase 4", "Q4 2026", "FinOps integration for cost optimization"],
        ["Phase 5", "Q1 2027", "Zero-touch operations with full AIOps"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1*inch, 1.2*inch, 3.8*inch])
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_koreops_whitepaper()
