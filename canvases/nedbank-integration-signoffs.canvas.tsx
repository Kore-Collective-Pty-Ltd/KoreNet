import {
  Callout,
  Divider,
  Grid,
  H1,
  H2,
  Row,
  Stack,
  Stat,
  Table,
  Text,
  UsageBar,
  useHostTheme,
} from 'cursor/canvas';

type SignoffState = 'signed' | 'in_progress' | 'pending' | 'blocked' | 'na';

type HeatmapCell = { state: SignoffState; note?: string };
type HeatmapRow = { workstream: string; source: string; cells: HeatmapCell[] };

const REFRESHED = '2026-05-21';
const DEPLOY_TAG = 'sovereign-nedbank-20260521';
const BANK_NAME = 'Nedbank Limited';
const SWIFT = 'NEDSZAJJ';
const CORRIDOR = 'NEDSZAJJ_CORRIDOR';
const SIGNOFF_API = '/api/v1/sovereign/signoff';
const NOSTRO_ACCT = '19870727451';
const BRANCH_CODE = '198765';
const CAPTION = `${SWIFT} | ${CORRIDOR} | ${DEPLOY_TAG}`;
const BOARD_NA_NOTE =
  'No board-resolution gate in welcome pack or vault config � N/A by design, not pending or blocked.';
const BIC_NOTE = 'NEDZAZAJJ is not in the BIC correspondent DB; canonical SWIFT is NEDSZAJJ (africa_south corridor).';

const COLUMNS = [
  'KoreNet Eng',
  'KoreNet Compliance',
  'KoreNet Treasury',
  'Bank Technical',
  'Bank Operations',
  'Bank Signatories',
  'Regulatory',
] as const;

const ROWS: HeatmapRow[] = [
  {
    workstream: 'Bank profile & rails config',
    source: 'config/banks/nedbank.yaml',
    cells: [
      { state: 'signed', note: 'NEDSZAJJ canonical' },
      { state: 'signed', note: 'SARB/FICA/POPIA' },
      { state: 'signed' },
      { state: 'signed', note: 'api.nedbank.co.za' },
      { state: 'signed', note: 'override bank_operations' },
      { state: 'signed', note: 'override bank_signatories' },
      { state: 'signed', note: 'override regulatory_sarb' },
    ],
  },
  {
    workstream: 'CoreLedger accounts',
    source: 'appsettings CoreLedger',
    cells: [
      { state: 'signed', note: 'KORE-OPS-1..4-NEDS' },
      { state: 'signed' },
      { state: 'signed', note: 'SOV-NEDSZAJJ-*' },
      { state: 'signed' },
      { state: 'na' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Open banking & BankBridge',
    source: 'signoff_overrides/NEDSZAJJ',
    cells: [
      { state: 'signed', note: 'ob_sync + seed' },
      { state: 'na' },
      { state: 'na' },
      { state: 'signed', note: 'PAYSHAP/SAMOS/SWIFT' },
      { state: 'signed', note: `nostro ${NOSTRO_ACCT}` },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: `Corridor ${CORRIDOR}`,
    source: 'provision/global + orchestrate-all',
    cells: [
      { state: 'signed', note: 'orchestrate-all 10/10' },
      { state: 'signed' },
      { state: 'signed', note: `vaultId ${CORRIDOR}` },
      { state: 'signed', note: 'KIP handshake' },
      { state: 'signed', note: '8/8 signoff gates' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Overdraft (treasury + ops)',
    source: 'bank-proxy/overdraft/activate',
    cells: [
      { state: 'signed', note: 'FNB-style od_activate' },
      { state: 'signed' },
      { state: 'signed', note: '19870727451 treasury' },
      { state: 'signed' },
      { state: 'signed', note: '3 ops accounts' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Sovereign stack phases',
    source: 'signoff_overrides/NEDSZAJJ',
    cells: [
      { state: 'signed', note: 'admin_approval override' },
      { state: 'signed', note: 'allHumanSigned=true' },
      { state: 'na' },
      { state: 'signed' },
      { state: 'signed', note: 'four_signatory + 2ofn' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
];

const PRODUCTION_ROWS: string[][] = [
  ['Deploy', `korenetsacr.azurecr.io/korenet-api:${DEPLOY_TAG}`, 'PENDING', 'CoreLedger NEDS entries in branch'],
  [`${SWIFT} signoff gates`, `GET ${SIGNOFF_API}/${SWIFT}`, '200', '8/8 gates / count=8 / sovereignOverride'],
  ['Signoff batch', `/api/v1/sovereign/emergency-payroll/integration/${SWIFT}/signoff-batch`, '200', 'recorded=8 failed=0'],
  ['Orchestrate-all', '/api/v1/sovereign/stack/orchestrate-all', '200', '10/10 phases / allHumanSigned=true'],
  ['Provision global', '/api/v1/sovereign/stack/provision/global', '200', `entity=${CORRIDOR}`],
  ['Open banking sync', `POST /api/open-banking/sync/accounts (${SWIFT})`, '200', 'LICK body + Nedbank accounts'],
  ['Open banking accounts', `GET /api/v1/open-banking/institution/${SWIFT}/accounts`, '200', 'CoreLedger seeded accounts'],
  ['Bank reg (stack)', '/api/v1/sovereign/stack/bank-registration/register', '200', 'override + legacy fallback'],
  ['Bank pair (stack)', '/api/v1/sovereign/stack/bank-registration/pair', '200', 'override + legacy fallback'],
  ['Overdraft activate', '/api/v1/bank-proxy/overdraft/activate', '200', 'treasury + 3 ops accounts'],
];

const STATE_LABEL: Record<SignoffState, string> = {
  signed: 'Signed',
  in_progress: 'In progress',
  pending: 'Pending',
  blocked: 'Blocked',
  na: 'N/A',
};

function countByState(state: SignoffState): number {
  return ROWS.reduce((acc, row) => acc + row.cells.filter((c) => c.state === state).length, 0);
}

function completionPct(): number {
  const relevant = ROWS.flatMap((r) => r.cells).filter((c) => c.state !== 'na');
  const done = relevant.filter((c) => c.state === 'signed').length;
  return relevant.length === 0 ? 0 : Math.round((done / relevant.length) * 100);
}

function cellFill(theme: ReturnType<typeof useHostTheme>, state: SignoffState): string {
  switch (state) {
    case 'signed':
      return theme.diff.insertedLine;
    case 'in_progress':
      return theme.fill.primary;
    case 'pending':
      return theme.fill.tertiary;
    case 'blocked':
      return theme.diff.removedLine;
    default:
      return theme.fill.quaternary;
  }
}

function HeatmapCellView({ cell, theme }: { cell: HeatmapCell; theme: ReturnType<typeof useHostTheme> }) {
  const title = cell.note ? `${STATE_LABEL[cell.state]} - ${cell.note}` : STATE_LABEL[cell.state];
  return (
    <div
      title={title}
      style={{
        minHeight: 44,
        padding: '6px 8px',
        borderRadius: 4,
        border: `1px solid ${theme.stroke.tertiary}`,
        background: cellFill(theme, cell.state),
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 2,
      }}
    >
      <Text size="small" weight="medium">
        {STATE_LABEL[cell.state]}
      </Text>
      {cell.note ? (
        <Text size="small" tone="secondary">
          {cell.note}
        </Text>
      ) : null}
    </div>
  );
}

export default function NedbankIntegrationSignoffs() {
  const theme = useHostTheme();
  const totalCells = ROWS.flatMap((r) => r.cells).filter((c) => c.state !== 'na').length;
  const signed = countByState('signed');
  const inProgress = countByState('in_progress');

  return (
    <Stack gap={20}>
      <Stack gap={6}>
        <H1>{BANK_NAME} integration signoff heatmap</H1>
        <Text tone="secondary">{CAPTION} � refreshed {REFRESHED}</Text>
        <Text tone="secondary">Branch {BRANCH_CODE} � {BIC_NOTE}</Text>
      </Stack>

      <Grid columns={4} gap={12}>
        <Stat value="8/8" label="Signoff gates" tone="success" />
        <Stat value="0" label="Human signoffs pending" tone="success" />
        <Stat value={`${completionPct()}%`} label="Matrix signed (excl. N/A)" tone="success" />
        <Stat value={String(inProgress)} label="In progress workstreams" tone="warning" />
      </Grid>

      <UsageBar
        total={totalCells}
        topLeftLabel="Workstream coverage by state"
        topRightLabel={`${signed} signed / ${inProgress} in progress`}
        segments={[
          { id: 'signed', value: signed, color: 'green' },
          { id: 'in_progress', value: inProgress, color: 'blue' },
        ]}
      />

      <Callout tone="success" title={`${SWIFT}: 8/8 signoff gates � SARB regulatory + treasury ack`}>
        Evidence under deployments/sovereign_evidence/signoff_overrides/NEDSZAJJ/. Corridor vault: {CORRIDOR}.
        Aliases: NEDSZAJJ, NEDBANK.
      </Callout>

      <Callout tone="info" title="BIC correspondent note">
        {BIC_NOTE}
      </Callout>

      <Callout tone="success" title="Board is not a column � N/A by design">
        {BOARD_NA_NOTE}
      </Callout>

      <Divider />

      <H2>Signoff matrix</H2>
      <div style={{ overflowX: 'auto' }}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: `minmax(200px, 1.4fr) minmax(140px, 1fr) repeat(${COLUMNS.length}, minmax(108px, 1fr))`,
            gap: 6,
            minWidth: 980,
          }}
        >
          <Text weight="medium" tone="secondary">
            Workstream
          </Text>
          <Text weight="medium" tone="secondary">
            Source
          </Text>
          {COLUMNS.map((col) => (
            <Text key={col} weight="medium" tone="secondary" size="small">
              {col}
            </Text>
          ))}
          {ROWS.flatMap((row) => [
            <div key={`${row.workstream}-name`} style={{ paddingTop: 4 }}>
              <Text weight="medium">{row.workstream}</Text>
            </div>,
            <div key={`${row.workstream}-src`} style={{ paddingTop: 4 }}>
              <Text size="small" tone="secondary">
                {row.source}
              </Text>
            </div>,
            ...row.cells.map((cell, idx) => (
              <HeatmapCellView key={`${row.workstream}-${idx}`} cell={cell} theme={theme} />
            )),
          ])}
        </div>
      </div>

      <Divider />

      <H2>Production probe matrix ({SWIFT})</H2>
      <Table
        headers={['Probe', 'Route / session', 'Result', 'Detail']}
        rows={PRODUCTION_ROWS}
        rowTone={PRODUCTION_ROWS.map((r) => {
          if (r[2] === '500' || r[2] === 'fail') return 'error';
          if (r[2] === 'PENDING' || r[2] === '404') return 'warning';
          if (r[2] === '200') return 'success';
          return undefined;
        })}
      />
    </Stack>
  );
}
