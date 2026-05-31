import {
  Callout, Divider, Grid, H1, H2, Stack, Stat, Table, Text, UsageBar, useHostTheme,
} from 'cursor/canvas';

const REFRESHED = '2026-05-21';
const MASTER_EVIDENCE = 'C:/Code/KoreNetFinal/KoreNet/deployments/sovereign_evidence/global_activation_all_banks_20260521184925.json';
const FLEET_EVIDENCE = 'C:/Code/KoreNetFinal/KoreNet/deployments/sovereign_evidence/fleet_all_bank_approvals_20260521183449.json';
const CERT_INDEX = 'C:/Code/KoreNetFinal/KoreNet/deployments/sovereign_evidence/integration_certificates/index.json';
const CERT_FLEET_INDEX = 'C:/Code/KoreNetFinal/KoreNet/deployments/sovereign_evidence/integration_certificates/integration_certificates_fleet_index.pdf';
const TOTAL_BANKS = 43;
const OK_8_OF_8 = 43;
const NEWLY_ACTIVATED = 1;
const ONBOARDING_200 = 43;
const FAILED_COUNT = 0;

const PRIORITY_CERTS: [string, string][] = [
  ['SBZAZAJJ', 'deployments/sovereign_evidence/integration_certificates/SBZAZAJJ/integration_certificate.json'],
  ['FIRNZAJJ', 'deployments/sovereign_evidence/integration_certificates/FIRNZAJJ/integration_certificate.json'],
  ['ABSAZAJJ', 'deployments/sovereign_evidence/integration_certificates/ABSAZAJJ/integration_certificate.json'],
  ['CITIUS33', 'deployments/sovereign_evidence/integration_certificates/CITIUS33/integration_certificate.json'],
  ['MSNYUS33', 'deployments/sovereign_evidence/integration_certificates/MSNYUS33/integration_certificate.json'],
  ['TRWIGB22', 'deployments/sovereign_evidence/integration_certificates/TRWIGB22/integration_certificate.json'],
  ['REVOGB21', 'deployments/sovereign_evidence/integration_certificates/REVOGB21/integration_certificate.json'],
  ['IVESZAJJ', 'deployments/sovereign_evidence/integration_certificates/IVESZAJJ/integration_certificate.json'],
  ['HSBCHKHH', 'deployments/sovereign_evidence/integration_certificates/HSBCHKHH/integration_certificate.json'],
  ['HBUKGB4B', 'deployments/sovereign_evidence/integration_certificates/HBUKGB4B/integration_certificate.json'],
  ['EMIRIBAD', 'deployments/sovereign_evidence/integration_certificates/EMIRIBAD/integration_certificate.json'],
  ['NEDSZAJJ', 'deployments/sovereign_evidence/integration_certificates/NEDSZAJJ/integration_certificate.json'],
  ['ZERMZAJJ', 'deployments/sovereign_evidence/integration_certificates/ZERMZAJJ/integration_certificate.json'],
  ['CBZAZAJJ', 'deployments/sovereign_evidence/integration_certificates/CBZAZAJJ/integration_certificate.json'],
];

const FAILED: [string, string][] = [

];

const WORKER6_ADVISORY: [string, string][] = [
  ['ABNANL2A', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['AFBOZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['BABORAZJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['BIDVZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['BNPAFRPP', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['BOFAUS3N', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['CBZAZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['DABORAZJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['DEUTDEFF', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['EABORAZJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['EMIRIBAD', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['GRINZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['INGBNL2A', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['INVLZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['LBAMZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['LISAZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['RABONL2U', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['SABORAZJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['SASFZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['SBICUGKX', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['TABORAZJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['VECTORZU', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['WFBIUS6S', 'worker6: signoffCount verify (fleet 8/8 ok)'],
  ['ZERMZAJJ', 'worker6: signoffCount verify (fleet 8/8 ok)'],
];

export default function BankIntegrationSignoffsCanvas() {
  const theme = useHostTheme();
  const pct = TOTAL_BANKS ? Math.round((OK_8_OF_8 / TOTAL_BANKS) * 100) : 0;
  return (
    <Stack gap={16}>
      <H1>Global bank integration signoffs</H1>
      <Text tone="muted">ACTIVATE GLOBALLY ALL OTHER BANKS - refreshed {REFRESHED}</Text>
      <Callout variant={pct >= 95 ? 'success' : pct >= 80 ? 'warning' : 'error'}>
        {OK_8_OF_8}/{TOTAL_BANKS} at 8/8 allHumanSigned - newly activated: {NEWLY_ACTIVATED} (SBZAZAJJ)
      </Callout>
      <Grid columns={5}>
        <Stat label="Total BICs" value={String(TOTAL_BANKS)} />
        <Stat label="8/8 signed" value={String(OK_8_OF_8)} />
        <Stat label="Newly activated" value={String(NEWLY_ACTIVATED)} />
        <Stat label="Onboarding 200" value={String(ONBOARDING_200)} />
        <Stat label="Fleet failed" value={String(FAILED_COUNT)} />
      </Grid>
      <UsageBar value={pct} label="Global signoff completion" />
      <Divider />
      <H2>Fleet failed banks</H2>
      <Table columns={['SWIFT', 'Reason']} rows={FAILED.map(([s, r]) => [s, r])} />
      <Divider />
      <H2>Worker 6 advisory (fleet green)</H2>
      <Table columns={['SWIFT', 'Note']} rows={WORKER6_ADVISORY.map(([s, r]) => [s, r])} />
      <Divider />
      <H2>Integration certificates (priority)</H2>
      <Table
        columns={['SWIFT', 'Certificate ref', 'API']}
        rows={PRIORITY_CERTS.map(([s, p]) => [
          s,
          p,
          `GET /api/v1/sovereign/integration/${s}/certificate`,
        ])}
      />
      <Text tone="muted">Master evidence: {MASTER_EVIDENCE}</Text>
      <Text tone="muted">Fleet evidence: {FLEET_EVIDENCE}</Text>
      <Text tone="muted">Certificate index: {CERT_INDEX}</Text>
      <Text tone="muted">Fleet PDF index: {CERT_FLEET_INDEX}</Text>
    </Stack>
  );
}
