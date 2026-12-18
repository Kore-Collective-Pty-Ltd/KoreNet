import {
  Callout, Divider, Grid, H1, H2, Stack, Stat, Table, Text, UsageBar, useHostTheme,
} from 'cursor/canvas';

const REFRESHED = '2026-06-10';
const MASTER_EVIDENCE = 'C:/Code/KoreNetFinal/KoreNet/deployments/sovereign_evidence/fleet_all_bank_approvals_20260610221200.json';
const TOTAL_BANKS = 167;
const OK_8_OF_8 = 0;
const ONBOARDING_200 = 0;
const FAILED_COUNT = 167;

const FAILED: [string, string][] = [
  ['AAAARSBG', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAACKWKW', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAADFRP1', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAAJBG21', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAAMFRP1', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AACLZAJJ', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAIBIQBA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AALLSOSG', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAMNAU21', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AARMYESA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AARPAEAA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AASHMUM1', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AASRDZA1', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AASVIND1', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['AAVLCLR9', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABAOAU41', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABAYETAA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBAZMLU', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBGBHBM', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBLBDDH', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBLINBB', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBMMAMC', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABBRRWRW', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCBBRSP', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCBKYKX', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCFUGKA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCIBHBM', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCJJOAM', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCKMUMU', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
  ['ABCLKENA', 'onboarding; signoff-batch; bank_operations; bank_signatories'],
];

export default function BankIntegrationSignoffsCanvas() {
  const theme = useHostTheme();
  const pct = TOTAL_BANKS ? Math.round((OK_8_OF_8 / TOTAL_BANKS) * 100) : 0;
  return (
    <Stack gap={16}>
      <H1>Fleet bank integration signoffs</H1>
      <Text tone="muted">Sovereign override all corridors - refreshed {REFRESHED}</Text>
      <Callout variant={pct >= 95 ? 'success' : pct >= 80 ? 'warning' : 'error'}>
        {OK_8_OF_8}/{TOTAL_BANKS} at 8/8 allHumanSigned - onboarding 200: {ONBOARDING_200}
      </Callout>
      <Grid columns={4}>
        <Stat label="Total banks" value={String(TOTAL_BANKS)} />
        <Stat label="8/8 signed" value={String(OK_8_OF_8)} />
        <Stat label="Onboarding 200" value={String(ONBOARDING_200)} />
        <Stat label="Failed" value={String(FAILED_COUNT)} />
      </Grid>
      <UsageBar value={pct} label="Fleet signoff completion" />
      <Divider />
      <H2>Failed banks</H2>
      <Table columns={['SWIFT', 'Reason']} rows={FAILED.map(([s, r]) => [s, r])} />
      <Text tone="muted">Evidence: {MASTER_EVIDENCE}</Text>
    </Stack>
  );
}
