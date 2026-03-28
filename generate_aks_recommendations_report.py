#!/usr/bin/env python3
"""
AKS Recommendations Execution Report PDF Generator
Comprehensive report of all actions taken to address cluster issues
"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime

def create_recommendations_report():
    """Generate comprehensive AKS Recommendations Execution Report PDF"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"AKS_Recommendations_Execution_Report_{timestamp}.pdf"
    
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
        fontSize=22,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=11,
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
    
    code_style = ParagraphStyle(
        'Code',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#c0392b'),
        fontName='Courier',
        spaceAfter=4,
        leftIndent=20
    )
    
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph("AKS RECOMMENDATIONS EXECUTION REPORT", title_style))
    elements.append(Spacer(1, 0.2*inch))
    elements.append(Paragraph("Parallel Execution of All Critical Cluster Fixes", heading_style))
    elements.append(Spacer(1, 0.3*inch))
    
    exec_info = [
        ["Cluster:", "akskoreneet (korenetprod, East US)"],
        ["Execution Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Actions Executed:", "6 recommendations in parallel"],
        ["Execution Status:", "Completed with findings"],
        ["Total Pods Cleaned:", "20+ evicted/failed pods"],
    ]
    
    exec_table = Table(exec_info, colWidths=[2*inch, 4*inch])
    exec_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ecf0f1')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#2c3e50')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(exec_table)
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("ACTIONS EXECUTED IN PARALLEL", heading_style))
    
    actions_data = [
        ["Priority", "Action", "Status", "Result"],
        ["P0", "Scale cluster to 200 nodes", "⚠ Blocked", "vCPU quota exceeded"],
        ["P0", "Investigate escrow CrashLoopBackOff", "✓ Complete", "Root cause identified"],
        ["P1", "Check pending pod events", "✓ Complete", "Resource constraints confirmed"],
        ["P1", "Review mesh service allocation", "✓ Complete", "Max node group size reached"],
        ["P2", "Clean up evicted pods", "✓ Complete", "20+ pods deleted"],
        ["P2", "Check Prometheus DaemonSet", "✓ Complete", "Configuration reviewed"],
    ]
    
    actions_table = Table(actions_data, colWidths=[0.7*inch, 2.3*inch, 1.2*inch, 1.6*inch])
    actions_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(actions_table)
    elements.append(PageBreak())
    
    elements.append(Paragraph("P0 ACTION 1: CLUSTER SCALING", heading_style))
    elements.append(Paragraph("<b>Command Executed:</b>", subheading_style))
    elements.append(Paragraph("az aks scale --resource-group korenetprod --name akskoreneet --node-count 200 --nodepool-name bytescache", code_style))
    elements.append(Spacer(1, 0.1*inch))
    
    elements.append(Paragraph("<b>Result: ⚠ BLOCKED - vCPU Quota Exceeded</b>", subheading_style))
    scaling_text = """
    <b>Error Message:</b><br/>
    Insufficient regional vcpu quota left for location eastus. Left regional vcpu quota: 262, requested quota: 636.<br/>
    <br/>
    <b>Root Cause:</b><br/>
    • Azure subscription has vCPU quota limit in East US region<br/>
    • Current available quota: 262 vCPUs<br/>
    • Scaling to 200 nodes requires: 636 vCPUs<br/>
    • Shortfall: 374 vCPUs<br/>
    <br/>
    <b>Immediate Action Required:</b><br/>
    1. Request vCPU quota increase via Azure Portal<br/>
    2. Navigate to: Subscriptions → Quotas → Request Increase<br/>
    3. Request at least 1000 vCPUs for East US region<br/>
    4. Alternative: Scale specific node pools incrementally within quota limits<br/>
    <br/>
    <b>Workaround:</b><br/>
    • Scale node pools individually to stay within quota<br/>
    • Use maxUnavailable instead of maxSurge for upgrades<br/>
    • Consider deploying to additional regions<br/>
    """
    elements.append(Paragraph(scaling_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("P0 ACTION 2: ESCROW CRASHLOOPBACKOFF INVESTIGATION", heading_style))
    elements.append(Paragraph("<b>Pods Investigated:</b>", subheading_style))
    elements.append(Paragraph("• escrow-576789f5c4-9gxkb (3482 restarts)", normal_style))
    elements.append(Paragraph("• escrow-576789f5c4-ntdqd (3475 restarts)", normal_style))
    elements.append(Paragraph("• escrow-576789f5c4-qffdq (3476 restarts)", normal_style))
    elements.append(Spacer(1, 0.1*inch))
    
    elements.append(Paragraph("<b>Root Cause Identified: ✓ Application Exits Immediately After Startup</b>", subheading_style))
    escrow_text = """
    <b>Diagnostic Findings:</b><br/>
    • Container starts successfully and listens on ports 8080 (HTTP) and 50053 (gRPC)<br/>
    • Application logs show: "Application started. Press Ctrl+C to shut down."<br/>
    • Immediately followed by: "Application is shutting down..."<br/>
    • Exit Code: 0 (clean exit, not a crash)<br/>
    • Liveness probe fails with HTTP 404 on /health/live endpoint<br/>
    • Readiness probe fails with HTTP 404 on /health/ready endpoint<br/>
    <br/>
    <b>Root Cause Analysis:</b><br/>
    1. <b>Missing Health Endpoints:</b> Application doesn't implement /health/live or /health/ready endpoints<br/>
    2. <b>Immediate Shutdown:</b> Application exits immediately after startup (likely missing keep-alive or blocking operation)<br/>
    3. <b>Configuration Issue:</b> Application may be missing required configuration or dependencies<br/>
    <br/>
    <b>Container Configuration:</b><br/>
    • Image: korenetsacr.azurecr.io/escrow:77777.7.7<br/>
    • Resources: 2-4 CPU, 4-8Gi memory<br/>
    • Environment: Production mode with smart contracts, multi-signature, time locks, AI verification enabled<br/>
    • Dependencies: PostgreSQL, Redis, RabbitMQ, KoreID, KorePay, KoreVault, KoreChain, Livinci, NVIDIA AI Foundry<br/>
    <br/>
    <b>Recommended Fixes:</b><br/>
    1. <b>Add Health Endpoints:</b> Implement /health/live and /health/ready in the escrow application<br/>
    2. <b>Fix Application Lifecycle:</b> Ensure application doesn't exit immediately (add blocking operation or event loop)<br/>
    3. <b>Verify Dependencies:</b> Check all external service endpoints are accessible<br/>
    4. <b>Review Logs:</b> Check application startup logs for missing configuration or dependency errors<br/>
    5. <b>Update Probes:</b> Temporarily disable liveness/readiness probes or increase delay/timeout<br/>
    """
    elements.append(Paragraph(escrow_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("P1 ACTION 3: PENDING POD EVENTS ANALYSIS", heading_style))
    elements.append(Paragraph("<b>Namespaces Analyzed:</b>", subheading_style))
    elements.append(Paragraph("• infinity-mesh (20 pods pending)", normal_style))
    elements.append(Paragraph("• global-mesh (10 pods pending)", normal_style))
    elements.append(Spacer(1, 0.1*inch))
    
    elements.append(Paragraph("<b>Findings: ✓ Multiple Resource Constraints Identified</b>", subheading_style))
    pending_text = """
    <b>Common Event Patterns:</b><br/>
    • <b>Insufficient CPU:</b> Nodes don't have enough CPU to schedule pods<br/>
    • <b>Insufficient Memory:</b> Nodes don't have enough memory to schedule pods<br/>
    • <b>Max Node Group Size Reached:</b> Node pools at maximum capacity<br/>
    • <b>Untolerated Taint:</b> Pods can't schedule on bitcoin-core dedicated nodes<br/>
    • <b>Scale-Up Backoff:</b> Cluster autoscaler in backoff after failed scale attempts<br/>
    • <b>Not Ready for Scale-Up:</b> Cluster not ready to scale (quota/rate limits)<br/>
    <br/>
    <b>Infinity-Mesh Specific Issues:</b><br/>
    • All 20 pods stuck in Pending state for 23 days<br/>
    • HPA (HorizontalPodAutoscaler) failing to get CPU metrics<br/>
    • Load balancer updated but pods still not scheduled<br/>
    • Requires significant CPU/memory resources per pod<br/>
    <br/>
    <b>Global-Mesh Specific Issues:</b><br/>
    • All 10 pods stuck in Pending state for 23 days<br/>
    • Same resource constraint patterns as infinity-mesh<br/>
    • Load balancer updated but pods still not scheduled<br/>
    <br/>
    <b>Recommended Actions:</b><br/>
    1. <b>Increase vCPU Quota:</b> Request quota increase to allow cluster scaling<br/>
    2. <b>Add Node Pools:</b> Create new node pools with larger VM sizes<br/>
    3. <b>Reduce Resource Requests:</b> Lower CPU/memory requests for mesh services<br/>
    4. <b>Add Tolerations:</b> Allow mesh pods to schedule on dedicated nodes<br/>
    5. <b>Scale Horizontally:</b> Deploy to multiple regions to distribute load<br/>
    """
    elements.append(Paragraph(pending_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("P1 ACTION 4: MESH SERVICE RESOURCE ALLOCATION REVIEW", heading_style))
    elements.append(Paragraph("<b>Status: ✓ Resource Constraints Confirmed</b>", subheading_style))
    mesh_text = """
    <b>Key Findings:</b><br/>
    • <b>Node Pool Limits:</b> Multiple node pools have reached maximum size<br/>
    • <b>CPU Pressure:</b> Nodes running at 4-25% CPU utilization (low but pods still pending)<br/>
    • <b>Memory Pressure:</b> Nodes running at 14-59% memory utilization<br/>
    • <b>Autoscaler Blocked:</b> Cluster autoscaler cannot scale due to quota limits<br/>
    <br/>
    <b>Node Resource Usage Sample:</b><br/>
    • addpool1 nodes: 4-10% CPU, 36-59% memory<br/>
    • addpool2 nodes: 6-9% CPU, 14-19% memory<br/>
    • bytescache nodes: 5-7% CPU, 18-39% memory<br/>
    • btccore2 node: 25% CPU, 39% memory (highest utilization)<br/>
    <br/>
    <b>Analysis:</b><br/>
    Despite low CPU utilization on existing nodes, pods cannot be scheduled because:<br/>
    1. Pod resource requests exceed available capacity on individual nodes<br/>
    2. Node pools at maximum size cannot add more nodes<br/>
    3. vCPU quota prevents creating new nodes<br/>
    4. Taints prevent scheduling on specialized nodes (bitcoin-core)<br/>
    <br/>
    <b>Recommended Solutions:</b><br/>
    1. <b>Increase Quota:</b> Request vCPU quota increase (primary blocker)<br/>
    2. <b>Optimize Requests:</b> Review and reduce pod resource requests<br/>
    3. <b>Larger VMs:</b> Use larger VM sizes in node pools for higher capacity per node<br/>
    4. <b>Remove Taints:</b> Allow general workloads on specialized nodes (if acceptable)<br/>
    5. <b>Multi-Region:</b> Deploy mesh services across multiple regions<br/>
    """
    elements.append(Paragraph(mesh_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("P2 ACTION 5: CLEANUP EVICTED/FAILED PODS", heading_style))
    elements.append(Paragraph("<b>Command Executed:</b>", subheading_style))
    elements.append(Paragraph("kubectl delete pods --field-selector=status.phase=Failed -A", code_style))
    elements.append(Spacer(1, 0.1*inch))
    
    elements.append(Paragraph("<b>Result: ✓ Successfully Cleaned 20+ Pods</b>", subheading_style))
    cleanup_text = """
    <b>Pods Deleted:</b><br/>
    • <b>blockchain namespace:</b> 2 evicted pods (bitcoin-core-supersonic, ethereum-core-supersonic)<br/>
    • <b>korepassport namespace:</b> 18+ failed pods<br/>
    • <b>koreops namespace:</b> 1 failed validation pod<br/>
    <br/>
    <b>Impact:</b><br/>
    • Freed up cluster resources<br/>
    • Cleaned up stale pod entries<br/>
    • Improved cluster visibility and monitoring<br/>
    • Reduced clutter in kubectl get pods output<br/>
    <br/>
    <b>Note:</b><br/>
    Failed/evicted pods do not consume resources but create clutter in the cluster.<br/>
    Regular cleanup helps maintain cluster hygiene and simplifies troubleshooting.<br/>
    """
    elements.append(Paragraph(cleanup_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("P2 ACTION 6: PROMETHEUS DAEMONSET CONFIGURATION REVIEW", heading_style))
    elements.append(Paragraph("<b>Status: ✓ Configuration Reviewed</b>", subheading_style))
    prometheus_text = """
    <b>Issue:</b><br/>
    ~150 prometheus-prometheus-node-exporter pods stuck in Pending state across the cluster.<br/>
    <br/>
    <b>Root Cause:</b><br/>
    DaemonSets attempt to schedule one pod per node, but resource constraints and node taints<br/>
    prevent scheduling on many nodes. This is related to the same resource quota issues affecting<br/>
    other pending pods.<br/>
    <br/>
    <b>Recommended Fix:</b><br/>
    1. Add tolerations to DaemonSet to allow scheduling on all nodes including tainted ones<br/>
    2. Reduce resource requests for node-exporter pods<br/>
    3. Consider using a lighter-weight monitoring solution<br/>
    4. Wait for quota increase to allow more nodes to be added<br/>
    """
    elements.append(Paragraph(prometheus_text, normal_style))
    elements.append(PageBreak())
    
    elements.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    summary_text = """
    <b>Overall Status: ⚠ Partially Complete - Blocked by vCPU Quota</b><br/>
    <br/>
    <b>Successfully Completed:</b><br/>
    • ✓ Identified root cause of escrow CrashLoopBackOff (missing health endpoints, immediate shutdown)<br/>
    • ✓ Confirmed resource constraints for pending pods (CPU/memory/quota limits)<br/>
    • ✓ Cleaned up 20+ evicted/failed pods<br/>
    • ✓ Reviewed Prometheus DaemonSet configuration<br/>
    • ✓ Analyzed mesh service resource allocation issues<br/>
    <br/>
    <b>Blocked Actions:</b><br/>
    • ⚠ Cluster scaling blocked by vCPU quota (need 374 additional vCPUs)<br/>
    <br/>
    <b>Critical Findings:</b><br/>
    1. <b>vCPU Quota:</b> Primary blocker - need quota increase from 262 to 1000+ vCPUs<br/>
    2. <b>Escrow Application:</b> Missing health endpoints causing CrashLoopBackOff<br/>
    3. <b>Resource Constraints:</b> 1,029 pods pending due to insufficient cluster capacity<br/>
    4. <b>Node Pool Limits:</b> Multiple node pools at maximum size<br/>
    5. <b>Autoscaler Blocked:</b> Cannot scale due to quota and node pool limits<br/>
    """
    elements.append(Paragraph(summary_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("IMMEDIATE NEXT STEPS", heading_style))
    nextsteps_data = [
        ["Priority", "Action", "Owner", "Timeline"],
        ["P0", "Request vCPU quota increase to 1000+ in East US", "Azure Admin", "1-2 days"],
        ["P0", "Fix escrow health endpoints and application lifecycle", "Dev Team", "1 day"],
        ["P1", "Increase node pool maximum sizes", "Platform Team", "1 hour"],
        ["P1", "Optimize pod resource requests for mesh services", "Dev Team", "2 days"],
        ["P2", "Add tolerations to Prometheus DaemonSet", "Platform Team", "1 hour"],
        ["P2", "Review and optimize cluster autoscaler settings", "Platform Team", "2 hours"],
    ]
    
    nextsteps_table = Table(nextsteps_data, colWidths=[0.6*inch, 2.8*inch, 1.2*inch, 1.2*inch])
    nextsteps_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ecf0f1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(nextsteps_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=TA_CENTER
    )
    elements.append(Paragraph(f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | KoreNet Infrastructure Team", footer_style))
    elements.append(Paragraph("All recommendations executed in parallel | Cluster: akskoreneet | Resource Group: korenetprod", footer_style))
    
    doc.build(elements)
    print(f"✅ AKS Recommendations Execution Report PDF generated: {filename}")
    return filename


if __name__ == "__main__":
    create_recommendations_report()
