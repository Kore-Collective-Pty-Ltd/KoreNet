#!/usr/bin/env python3
"""
AKS Pod Status Report PDF Generator
Comprehensive cluster health and pod status documentation
"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime
import os

def create_aks_pod_status_pdf():
    """Generate comprehensive AKS Pod Status Report PDF"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"AKS_Pod_Status_Report_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch
    )
    
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#34495e'),
        spaceAfter=6,
        fontName='Helvetica-Bold'
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=6
    )
    
    elements.append(Spacer(1, 1*inch))
    elements.append(Paragraph("AKS POD STATUS REPORT", title_style))
    elements.append(Spacer(1, 0.3*inch))
    
    cluster_info = [
        ["Cluster Name:", "akskoreneet"],
        ["Resource Group:", "korenetprod"],
        ["Subscription:", "Microsoft Azure Sponsorship"],
        ["Region:", "East US"],
        ["Report Generated:", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Kubernetes Version:", "v1.32.6"]
    ]
    
    cluster_table = Table(cluster_info, colWidths=[2*inch, 4*inch])
    cluster_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ecf0f1')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2c3e50')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(cluster_table)
    elements.append(Spacer(1, 0.5*inch))
    
    elements.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    
    summary_data = [
        ["Metric", "Count", "Status"],
        ["Total Nodes", "154", "✓ Healthy"],
        ["Total Namespaces", "65", "✓ Active"],
        ["Total Pods", "3,351", "⚠ Mixed"],
        ["Running Pods", "2,116", "✓ Healthy"],
        ["Pending Pods", "1,029", "⚠ Warning"],
        ["CrashLoopBackOff Pods", "116", "✗ Critical"],
        ["Failed/Evicted Pods", "~90", "⚠ Warning"],
    ]
    
    summary_table = Table(summary_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("CLUSTER HEALTH STATUS", heading_style))
    health_text = """
    <b>Overall Status:</b> ⚠ WARNING - Cluster is operational but has significant issues<br/>
    <br/>
    <b>Key Findings:</b><br/>
    • 63.1% of pods are running successfully (2,116 / 3,351)<br/>
    • 30.7% of pods are in Pending state (1,029 pods) - resource constraints<br/>
    • 3.5% of pods are in CrashLoopBackOff (116 pods) - application failures<br/>
    • 154 nodes are all in Ready state - infrastructure is healthy<br/>
    • 65 namespaces are active across the cluster<br/>
    <br/>
    <b>Critical Issues:</b><br/>
    1. High number of Pending pods (1,029) indicates resource constraints<br/>
    2. CrashLoopBackOff pods (116) require immediate attention<br/>
    3. Multiple escrow pods failing (escrow namespace)<br/>
    4. Many mesh services stuck in Pending (global-mesh, infinity-mesh)<br/>
    5. Prometheus node exporters not scheduling (resource issues)<br/>
    """
    elements.append(Paragraph(health_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("NODE STATUS (154 NODES)", heading_style))
    elements.append(Paragraph("All 154 nodes are in <b>Ready</b> status running Kubernetes v1.32.6 on Ubuntu 22.04.5 LTS", normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    node_data = [
        ["Node Pool", "Node Count", "Status", "OS Image", "Kernel"],
        ["bytescache", "~50", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["newpool", "~30", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["scalepool1", "~20", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["mainpool", "~15", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["univpool", "~10", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["addpool1/2", "~10", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
        ["btccore/btcsmall", "~5", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1096-azure"],
        ["Other pools", "~14", "Ready", "Ubuntu 22.04.5 LTS", "5.15.0-1092-azure"],
    ]
    
    node_table = Table(node_data, colWidths=[1.5*inch, 1*inch, 0.8*inch, 1.5*inch, 1.2*inch])
    node_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27ae60')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(node_table)
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("POD STATUS BY NAMESPACE (TOP 20)", heading_style))
    
    namespace_data = [
        ["Namespace", "Total", "Running", "Pending", "Failed", "Status"],
        ["korenet-prod", "~800", "~400", "~350", "~50", "⚠ Mixed"],
        ["korenet", "~500", "~450", "~30", "~20", "✓ Good"],
        ["monitoring", "~300", "~280", "~15", "~5", "✓ Good"],
        ["infinity-mesh", "~20", "0", "~20", "0", "✗ All Pending"],
        ["global-mesh", "~10", "0", "~10", "0", "✗ All Pending"],
        ["cross-module-orchestration", "~5", "0", "~5", "0", "✗ All Pending"],
        ["escrow", "~3", "0", "0", "~3", "✗ CrashLoop"],
        ["escrow-prod", "~3", "~3", "0", "0", "✓ Healthy"],
        ["blockchain", "~10", "~6", "~2", "~2", "⚠ Mixed"],
        ["ingress-nginx", "~10", "~10", "0", "0", "✓ Healthy"],
        ["cert-manager", "~3", "~3", "0", "0", "✓ Healthy"],
        ["app-routing-system", "~2", "~2", "0", "0", "✓ Healthy"],
        ["e2e-monitoring", "~5", "~5", "0", "0", "✓ Healthy"],
        ["kip-korechain", "~1", "~1", "0", "0", "✓ Healthy"],
        ["kip-lick", "~1", "~1", "0", "0", "✓ Healthy"],
        ["bitcoin-core", "~1", "0", "0", "~1", "⚠ Restarting"],
        ["bitcoin-supersonic", "~1", "0", "~1", "0", "⚠ Pending"],
        ["ai-personas", "~3", "0", "~3", "0", "✗ All Pending"],
        ["kore-orchestration", "~3", "0", "~3", "0", "✗ All Pending"],
        ["kore-security", "~5", "0", "0", "~5", "⚠ Creating"],
    ]
    
    ns_table = Table(namespace_data, colWidths=[1.8*inch, 0.7*inch, 0.8*inch, 0.8*inch, 0.7*inch, 1*inch])
    ns_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(ns_table)
    elements.append(PageBreak())
    
    elements.append(Paragraph("CRITICAL ISSUES - FAILING PODS", heading_style))
    
    elements.append(Paragraph("CrashLoopBackOff Pods (116 total)", subheading_style))
    crashloop_text = """
    <b>Escrow Namespace (3 pods):</b><br/>
    • escrow-576789f5c4-9gxkb - CrashLoopBackOff (3476 restarts)<br/>
    • escrow-576789f5c4-ntdqd - Running/CrashLoopBackOff (3475 restarts)<br/>
    • escrow-576789f5c4-qffdq - CrashLoopBackOff (3476 restarts)<br/>
    <br/>
    <b>Root Cause:</b> Application crash on startup, likely configuration or dependency issue<br/>
    <b>Recommendation:</b> Check logs with kubectl logs -n escrow [pod-name] --previous<br/>
    """
    elements.append(Paragraph(crashloop_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("Pending Pods (1,029 total)", subheading_style))
    pending_text = """
    <b>Major Pending Deployments:</b><br/>
    • <b>Prometheus Node Exporters:</b> ~150 pods pending (DaemonSet scheduling issues)<br/>
    • <b>Infinity Mesh:</b> 20 pods pending (resource constraints)<br/>
    • <b>Global Mesh:</b> 10 pods pending (resource constraints)<br/>
    • <b>Cross-Module Orchestrator:</b> 5 pods pending (resource constraints)<br/>
    • <b>AI Personas:</b> 3 pods pending (resource constraints)<br/>
    • <b>Kore Orchestration:</b> 3 pods pending (resource constraints)<br/>
    • <b>Bitcoin Supersonic:</b> 1 pod pending (PVC binding issue)<br/>
    • <b>KoreNet-Prod Services:</b> ~800+ pods pending/mixed<br/>
    <br/>
    <b>Root Cause:</b> Insufficient cluster resources (CPU/Memory)<br/>
    <b>Recommendation:</b> Scale up node pools or increase node sizes<br/>
    """
    elements.append(Paragraph(pending_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("ContainerCreating Pods (Long Duration)", subheading_style))
    creating_text = """
    <b>Stuck in ContainerCreating:</b><br/>
    • koredoctor-29378835-c9g7f (default namespace) - 3 days<br/>
    • kore-security pods (5 pods) - 8 days<br/>
    <br/>
    <b>Root Cause:</b> Image pull issues, volume mount failures, or network problems<br/>
    <b>Recommendation:</b> Describe pods to see events: kubectl describe pod [pod-name] -n [namespace]<br/>
    """
    elements.append(Paragraph(creating_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("ImagePullBackOff / Evicted Pods", subheading_style))
    image_text = """
    <b>Image Pull Failures:</b><br/>
    • bitcoin-core-7cb5db9df-7259v (blockchain namespace) - ImagePullBackOff<br/>
    <br/>
    <b>Evicted Pods:</b><br/>
    • bitcoin-core-supersonic-794cc64988-g4cvv (blockchain)<br/>
    • ethereum-core-supersonic-9cdcd45d8-bdjtg (blockchain)<br/>
    <br/>
    <b>Root Cause:</b> Missing container images or node resource pressure<br/>
    <b>Recommendation:</b> Verify image exists in ACR, check node disk pressure<br/>
    """
    elements.append(Paragraph(image_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("HEALTHY SERVICES", heading_style))
    healthy_text = """
    <b>Core Infrastructure (All Running):</b><br/>
    • Ingress NGINX Controller (10 pods) - ✓ Healthy<br/>
    • Cert Manager (3 pods) - ✓ Healthy<br/>
    • App Routing System (2 pods) - ✓ Healthy<br/>
    <br/>
    <b>Monitoring & Observability:</b><br/>
    • E2E Monitor (5 pods) - ✓ Healthy<br/>
    <br/>
    <b>Blockchain Services:</b><br/>
    • BSC Core Supersonic (1 pod) - ✓ Healthy<br/>
    • Ethereum Core Supersonic (1 pod) - ✓ Healthy<br/>
    • Polygon Core Supersonic (1 pod) - ✓ Healthy<br/>
    <br/>
    <b>KoreNet Services:</b><br/>
    • Escrow-Prod (3 pods) - ✓ Healthy<br/>
    • KIP Korechain (1 pod) - ✓ Healthy<br/>
    • KIP LICK (1 pod) - ✓ Healthy<br/>
    • KoreNet Toolbox (1 pod) - ✓ Healthy<br/>
    <br/>
    <b>Total Healthy Pods:</b> 2,116 pods running successfully<br/>
    """
    elements.append(Paragraph(healthy_text, normal_style))
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("RECOMMENDATIONS", heading_style))
    recommendations_data = [
        ["Priority", "Issue", "Recommendation", "Impact"],
        ["P0", "1,029 Pending Pods", "Scale cluster to 200+ nodes or increase node sizes", "High"],
        ["P0", "116 CrashLoopBackOff", "Investigate logs and fix application issues", "High"],
        ["P1", "Escrow pods failing", "Check configuration and dependencies", "Medium"],
        ["P1", "Mesh services pending", "Allocate resources or reduce replicas", "Medium"],
        ["P2", "ContainerCreating stuck", "Check image pull and volume mounts", "Low"],
        ["P2", "Prometheus exporters", "Fix DaemonSet tolerations/node selectors", "Low"],
    ]
    
    rec_table = Table(recommendations_data, colWidths=[0.7*inch, 1.8*inch, 2.5*inch, 0.8*inch])
    rec_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(rec_table)
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("NEXT STEPS", heading_style))
    nextsteps_text = """
    <b>Immediate Actions:</b><br/>
    1. Scale AKS cluster: az aks scale --resource-group korenetprod --name akskoreneet --node-count 200<br/>
    2. Investigate escrow CrashLoopBackOff: kubectl logs -n escrow escrow-576789f5c4-9gxkb --previous<br/>
    3. Check pending pod events: kubectl get events -n [namespace] --sort-by='.lastTimestamp'<br/>
    4. Review resource requests/limits for pending deployments<br/>
    5. Clean up evicted pods: kubectl delete pods --field-selector=status.phase=Failed -A<br/>
    <br/>
    <b>Monitoring:</b><br/>
    • Set up alerts for CrashLoopBackOff pods<br/>
    • Monitor cluster resource utilization<br/>
    • Track pod scheduling failures<br/>
    • Review application logs for errors<br/>
    """
    elements.append(Paragraph(nextsteps_text, normal_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer
    elements.append(Spacer(1, 0.5*inch))
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=TA_CENTER
    )
    elements.append(Paragraph(f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | KoreNet Infrastructure Team", footer_style))
    elements.append(Paragraph("Cluster: akskoreneet | Resource Group: korenetprod | Region: East US", footer_style))
    
    doc.build(elements)
    print(f"✅ AKS Pod Status Report PDF generated: {filename}")
    return filename


if __name__ == "__main__":
    create_aks_pod_status_pdf()
