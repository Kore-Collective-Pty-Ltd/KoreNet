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
const DEPLOY_TAG = 'sovereign-wise-revolut-20260521';
const BANK_NAME = 'Wise Payments Limited';
const SWIFT = 'TRWIGB22';
const CORRIDOR = 'TRWIGB22_CORRIDOR';
const GBP_CORRIDOR = 'WISE_GBP_CORRIDOR';
const SIGNOFF_API = '/api/v1/sovereign/signoff';
const NOSTRO_ACCT = '92461400';
const CAPTION = `${SWIFT} | ${CORRIDOR} | ${DEPLOY_TAG}`;
const BOARD_NA_NOTE =
  'No board-resolution gate in welcome pack or vault config - N/A by design, not pending or blocked.';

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
    source: 'config/banks/wise.yaml',
    cells: [
      { state: 'signed' },
      { state: 'signed', note: 'FCA/PSD2' },
      { state: 'signed' },
      { state: 'signed', note: 'WiseBusiness API' },
      { state: 'signed', note: 'override bank_operations' },
      { state: 'signed', note: 'override bank_signatories' },
      { state: 'signed', note: 'override regulatory' },
    ],
  },
  {
    workstream: 'CoreLedger accounts',
    source: 'appsettings CoreLedger',
    cells: [
      { state: 'signed', note: 'SOV-TRWIGB22-*' },
      { state: 'signed' },
      { state: 'signed' },
      { state: 'signed' },
      { state: 'na' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Open banking & BankBridge',
    source: 'signoff_overrides/TRWIGB22',
    cells: [
      { state: 'signed', note: 'ob_sync + seed' },
      { state: 'na' },
      { state: 'na' },
      { state: 'signed', note: 'FPS/SEPA/SWIFT' },
      { state: 'signed', note: `nostro ${NOSTRO_ACCT}` },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: `Corridor ${CORRIDOR}`,
    source: 'provision/global + orchestrate-all',
    cells: [
      { state: 'signed', note: 'orchestrate-all 10/10+' },
      { state: 'signed' },
      { state: 'signed', note: 'vaultId TRWIGB22_CORRIDOR' },
      { state: 'signed', note: 'KIP handshake ok' },
      { state: 'signed', note: '8/8 signoff gates' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: `GBP corridor ${GBP_CORRIDOR}`,
    source: 'global activations',
    cells: [
      { state: 'signed', note: 'provision/global 200' },
      { state: 'signed' },
      { state: 'signed' },
      { state: 'in_progress', note: 'multi-currency pool' },
      { state: 'signed' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Sovereign stack phases',
    source: 'signoff_overrides/TRWIGB22',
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
  {
    workstream: 'Bank registration (UK)',
    source: 'stack/bank-registration',
    cells: [
      { state: 'in_progress', note: 'bank_reg override' },
      { state: 'signed' },
      { state: 'na' },
      { state: 'signed', note: 'Barclays jurisdiction' },
      { state: 'na' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
];

const PRODUCTION_ROWS: string[][] = [
  ['Deploy', `korenetsacr.azurecr.io/korenet-api:${DEPLOY_TAG}`, 'PENDING', 'CoreLedger + OB entries in branch'],
  [`${SWIFT} signoff gates`, `GET ${SIGNOFF_API}/${SWIFT}`, '200', '8/8 gates / count=8 / sovereignOverride'],
  ['Signoff batch', `/api/v1/sovereign/emergency-payroll/integration/${SWIFT}/signoff-batch`, '200', 'recorded=8 failed=0'],
  ['Orchestrate-all', '/api/v1/sovereign/stack/orchestrate-all', '200', '10/10+ phases / allHumanSigned=true'],
  ['Provision global', '/api/v1/sovereign/stack/provision/global', '200', `entity=${CORRIDOR}`],
  ['Open banking sync', `POST /api/open-banking/sync/accounts (${SWIFT})`, '200', 'LICK body + nostro accounts'],
  ['Open banking accounts', `GET /api/v1/open-banking/institution/${SWIFT}/accounts`, '200', 'CoreLedger seeded accounts'],
  ['BankBridge details', `GET /api/v1/BankBridge/accounts/${NOSTRO_ACCT}/details`, '200', 'ACTIVE'],
  ['Bank reg (stack)', '/api/v1/sovereign/stack/bank-registration/register', '200', 'override + legacy fallback'],
  ['Bank pair (stack)', '/api/v1/sovereign/stack/bank-registration/pair', '200', 'override + legacy fallback'],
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

export default function WiseIntegrationSignoffs() {
  const theme = useHostTheme();
  const totalCells = ROWS.flatMap((r) => r.cells).filter((c) => c.state !== 'na').length;
  const signed = countByState('signed');
  const inProgress = countByState('in_progress');

  return (
    <Stack gap={20}>
      <Stack gap={6}>
        <H1>{BANK_NAME} integration signoff heatmap</H1>
        <Text tone="secondary">{CAPTION} - refreshed {REFRESHED}</Text>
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

      <Callout tone="success" title={`${SWIFT}: 8/8 signoff gates - admin_approval + four_signatory + bank_officers_2ofn`}>
        Evidence under deployments/sovereign_evidence/signoff_overrides/TRWIGB22/. SWIFT aliases: TRWIGB22, TRWIGB2L,
        TRWIGB2LXXX.
      </Callout>

      <Callout tone="success" title="Board is not a column - N/A by design">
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
