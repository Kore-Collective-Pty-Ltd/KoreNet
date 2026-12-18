#!/usr/bin/env python3
"""Generate the European Central Bank regulatory evidence engagement proposal."""

from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY=colors.HexColor('#102A43'); BLUE=colors.HexColor('#1665A8'); LIGHT=colors.HexColor('#EEF3F8'); GREY=colors.HexColor('#5A6672')
OUTPUT=Path('docs/ecb/KoreNet_ECB_Regulatory_Evidence_Engagement_Proposal.pdf')
HOST='https://ecb.korenet.cloud'; PHRASE='CONFIRM ECB REGULATORY CREDENTIALS'

def styles():
    b=getSampleStyleSheet()
    return {'title':ParagraphStyle('t',parent=b['Title'],fontName='Helvetica-Bold',fontSize=19,leading=23,textColor=NAVY),
            'sub':ParagraphStyle('s',parent=b['Normal'],fontSize=10,leading=14,textColor=GREY,spaceAfter=10),
            'h2':ParagraphStyle('h',parent=b['Heading2'],fontName='Helvetica-Bold',fontSize=12.5,leading=16,textColor=NAVY,spaceBefore=12,spaceAfter=5),
            'body':ParagraphStyle('b',parent=b['Normal'],fontSize=9.7,leading=14,spaceAfter=6),
            'mono':ParagraphStyle('m',parent=b['Normal'],fontName='Courier',fontSize=7.8,leading=10.4,textColor=NAVY),
            'note':ParagraphStyle('n',parent=b['Normal'],fontName='Helvetica-Oblique',fontSize=8.8,leading=12,color=GREY)}

def p(x,s): return Paragraph(x,s['body'])
def grid(rows,widths):
    t=Table(rows,colWidths=widths,repeatRows=1); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('TEXTCOLOR',(0,0),(-1,0),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#C6D2DE')),('VALIGN',(0,0),(-1,-1),'TOP'),('PADDING',(0,0),(-1,-1),6)])); return t
def code(text,s):
    escaped='<br/>'.join(line.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace(' ','&nbsp;') for line in text.strip('\n').split('\n'))
    t=Table([[Paragraph(escaped,s['mono'])]],colWidths=[162*mm]); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),LIGHT),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#C6D2DE')),('PADDING',(0,0),(-1,-1),8)])); return t
def bullets(items,s): return ListFlowable([ListItem(p(x,s),leftIndent=12) for x in items],bulletType='bullet',start='•',leftIndent=14)

def build():
    s=styles(); OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    doc=SimpleDocTemplate(str(OUTPUT),pagesize=A4,leftMargin=24*mm,rightMargin=24*mm,topMargin=18*mm,bottomMargin=18*mm,title='ECB Regulatory Integration Pack',author='KoreNet')
    f=[]; f.append(Paragraph('European Central Bank &mdash; Regulatory Evidence Proposal',s['title'])); f.append(Paragraph(f'Proposal for regulatory evidence-submission engagement &nbsp;|&nbsp; {datetime.now(timezone.utc):%d %B %Y %H:%M UTC}',s['sub'])); f.append(HRFlowable(width='100%',thickness=1.1,color=BLUE,spaceAfter=10))
    f.append(Paragraph('1. Relationship posture',s['h2'])); f.append(p('KoreNet proposes technical engagement with the European Central Bank in its competent regulatory capacity and separately invites discussion of potential collaboration, subject to ECB authority, process and an executed written agreement. KoreNet does not represent that the ECB has accepted, endorsed or executed any relationship.',s));
    f.append(grid([[p('<b>Attribute</b>',s),p('<b>Current value</b>',s)],[p('Legal name',s),p('European Central Bank',s)],[p('Jurisdiction',s),p('European Union / euro area',s)],[p('Proposed technical role',s),p('Regulatory oversight and evidence receipt',s)],[p('Requested discussion',s),p('Potential collaboration, including a founding-partner concept, subject to ECB process and written agreement',s)],[p('Relationship status',s),p('PROPOSED_COLLABORATION_COUNTERPARTY',s)],[p('Partnership claim active',s),p('<b>No</b>',s)],[p('Payment / settlement authority',s),p('<b>None</b>',s)]],[48*mm,114*mm]))
    f.append(Paragraph('2. Regulatory topology',s['h2'])); f.append(code('''
 European Central Bank (proposed regulatory evidence engagement)
                  |  regulatory evidence API
                  v
       ecb.korenet.cloud/api/v1/ecb/regulatory
                  |
       +----------+----------+----------------+
       |                     |                |
 TARGET2/T2 + SEPA      wholesale digital   supervisory evidence
 corridor evidence      euro evidence        and status receipts
       |                     |                |
       +----------+----------+----------------+
                  |
     +------------+-------------+-------------+
     |                          |             |
 ABN AMRO pipeline       FNB pipeline   Standard Bank pipeline
 ECB-supervised EU leg   cross-border   cross-border / correspondent
''',s))
    f.append(PageBreak()); f.append(Paragraph('3. Service surface',s['h2'])); f.append(grid([[p('<b>Capability</b>',s),p('<b>Endpoint / behavior</b>',s)],[p('Health',s),p(f'{HOST}/api/v1/ecb/regulatory/health',s)],[p('Integration metadata',s),p(f'{HOST}/api/v1/ecb/regulatory/integration',s)],[p('Credential status',s),p(f'{HOST}/api/v1/ecb/regulatory/credentials/status',s)],[p('Secure credential page',s),p(f'{HOST}/regulatory-credentials',s)],[p('Evidence submission',s),p('POST /api/v1/ecb/regulatory/submissions (platform-authenticated; disabled until approved)',s)],[p('Submission status',s),p('GET /api/v1/ecb/regulatory/submissions/{submissionId}',s)]],[48*mm,114*mm]))
    f.append(Paragraph('4. Credential onboarding',s['h2'])); f.append(p('KoreNet requires six values for each environment. Sandbox and production are stored under different Key Vault prefixes and cannot overwrite one another.',s)); f.append(grid([[p('<b>Value</b>',s),p('<b>Purpose</b>',s)],[p('Client ID',s),p('OAuth client identifier',s)],[p('Client Secret',s),p('OAuth client secret',s)],[p('API / subscription key',s),p('Gateway subscription authentication',s)],[p('API base URL',s),p('Regulatory submission API origin',s)],[p('OAuth token URL',s),p('Client-credentials token endpoint',s)],[p('OAuth scope',s),p('Submission/status permission scope',s)]],[48*mm,114*mm])); f.append(p(f'Upload confirmation phrase: <font face="Courier">{PHRASE}</font>. The upload token is supplied separately and is never embedded in this PDF or the public page.',s))
    f.append(Paragraph('5. Submission controls',s['h2'])); f.append(bullets(['Every evidence item requires a 64-character SHA-256 digest and HTTPS evidence URI.','OAuth token acquisition, API-key presentation and idempotency headers are enforced.','Retries are bounded to three attempts for timeout, HTTP 429 and HTTP 5xx responses.','Production and sandbox submission are disabled by default and must be enabled separately.','No endpoint executes payments, approves settlements or mutates a financial ledger.','No partnership, regulatory approval, endorsement or sponsorship claim is active.'],s))
    f.append(PageBreak()); f.append(Paragraph('6. Corridors and supervisory scope',s['h2'])); f.append(grid([[p('<b>Corridor</b>',s),p('<b>ECB-facing evidence</b>',s)],[p('ABN AMRO ↔ FNB',s),p('Cross-border ISO 20022 evidence; ABN AMRO EU/TARGET2 leg; FNB ZAR leg; status and reconciliation proof.',s)],[p('ABN AMRO ↔ Standard Bank',s),p('Correspondent ISO 20022 evidence; ABN AMRO EU/TARGET2 leg; Standard Bank H2H leg.',s)],[p('FNB ↔ Standard Bank',s),p('Domestic ZAR corridor evidence where the transaction or institution creates ECB-relevant EU exposure.',s)],[p('Three-bank route',s),p('Consolidated evidence only after each participating bank rail is independently configured and armed.',s)],[p('TARGET2/T2',s),p('Settlement and finality evidence for euro-system legs.',s)],[p('SEPA',s),p('Euro credit-transfer evidence and status.',s)],[p('Wholesale digital euro',s),p('Evidence/oversight integration only; no issuance or transfer authority is conferred.',s)]],[48*mm,114*mm]))
    f.append(Paragraph('7. Activation sequence',s['h2'])); f.append(bullets(['ECB-authorised integration personnel provide sandbox credentials through the secure page.','KoreNet validates OAuth and submission/status compatibility in sandbox.','KoreNet and ECB agree report schemas, evidence retention and service-level expectations.','Any collaboration requires express approval under an executed written instrument by duly authorised ECB representatives.','Production credentials are loaded separately.','Production submission is enabled by an authorised deployment change; it remains read/report-only.'],s))
    f.append(Paragraph('8. Security and representation statement',s['h2'])); f.append(p('Credentials are stored in Azure Key Vault using AKS Workload Identity. Secret values are never logged or returned by status endpoints. Every capture and submission is correlation-ID tagged and written to the KoreNet audit trail. KoreNet is not authorised to speak for, bind, represent or exercise regulatory authority on behalf of the ECB. No regulatory approval, supervision decision, endorsement, sponsorship or production connectivity is claimed.',s)); f.append(Spacer(1,8)); f.append(HRFlowable(width='100%',thickness=.7,color=BLUE,spaceAfter=8)); f.append(Paragraph('Prepared by KoreNet. Proposal only unless and until expressly approved under an executed written instrument by duly authorised ECB representatives. External EU/ECB counsel should review before submission or publication.',s['note'])); doc.build(f); return OUTPUT

if __name__=='__main__':
    out=build(); print(f'written: {out.resolve()} ({out.stat().st_size:,} bytes)')
