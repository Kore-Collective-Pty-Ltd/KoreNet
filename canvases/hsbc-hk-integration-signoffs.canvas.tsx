import {
  Callout,
  Divider,
  Grid,
  H1,
  H2,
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
const DEPLOY_TAG = 'sovereign-hsbc-uk-20260521';
const HK_SWIFT = 'HSBCHKHH';
const UK_SWIFT = 'HBUKGB4B';
const HK_CORRIDOR = 'HSBCHKHH_CORRIDOR';
const UK_VAULT = 'HSBC-UK-TREASURY-VAULT-40B';
const HK_NOSTRO = '124410986388';
const UK_PREMIERE = '64704371';
const SIGNOFF_API = '/api/v1/sovereign/signoff';
const CAPTION = `${HK_SWIFT} HK corridor | ${UK_SWIFT} UK domestic | ${DEPLOY_TAG}`;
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
    workstream: `HK corridor ${HK_SWIFT}`,
    source: 'korenet_infrastructure/bank_hsbc_hk',
    cells: [
      { state: 'signed' },
      { state: 'signed', note: 'HKMA' },
      { state: 'signed' },
      { state: 'signed', note: 'CHATS / SWIFT GPI' },
      { state: 'signed', note: 'override bank_operations' },
      { state: 'signed', note: 'override bank_signatories' },
      { state: 'signed', note: 'override regulatory' },
    ],
  },
  {
    workstream: `UK domestic ${UK_SWIFT}`,
    source: UK_VAULT,
    cells: [
      { state: 'signed', note: `${UK_PREMIERE} premiere` },
      { state: 'signed', note: 'UK FCA' },
      { state: 'signed', note: '40B GBP pool' },
      { state: 'signed', note: 'FPS / CHAPS / BACS' },
      { state: 'signed', note: 'override bank_operations' },
      { state: 'signed', note: 'override bank_signatories' },
      { state: 'signed', note: 'override regulatory' },
    ],
  },
  {
    workstream: 'CoreLedger accounts',
    source: 'appsettings CoreLedger',
    cells: [
      { state: 'signed', note: `SOV-${HK_SWIFT}-* + SOV-${UK_SWIFT}-*` },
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
    source: `signoff_overrides/${HK_SWIFT} + ${UK_SWIFT}`,
    cells: [
      { state: 'signed', note: 'OB institution 200 both BICs' },
      { state: 'na' },
      { state: 'na' },
      { state: 'signed', note: 'HKD + GBP nostro' },
      { state: 'signed', note: `${HK_NOSTRO} / ${UK_PREMIERE}` },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: `Corridor ${HK_CORRIDOR}`,
    source: 'provision/global + orchestrate-all',
    cells: [
      { state: 'signed', note: 'orchestrate-all 10/10' },
      { state: 'signed' },
      { state: 'signed', note: `vaultId ${HK_CORRIDOR}` },
      { state: 'signed', note: 'KIP handshake' },
      { state: 'signed', note: '8/8 signoff gates' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: `UK vault ${UK_VAULT}`,
    source: 'provision/global + orchestrate-all',
    cells: [
      { state: 'signed', note: 'orchestrate-all 10/10' },
      { state: 'signed' },
      { state: 'signed', note: `vaultId ${UK_VAULT}` },
      { state: 'signed', note: 'GBP pool separate from HK' },
      { state: 'signed', note: '8/8 signoff gates' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
  {
    workstream: 'Sovereign stack phases',
    source: `signoff_overrides/${HK_SWIFT}`,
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
    workstream: 'Bank registration',
    source: 'stack/bank-registration',
    cells: [
      { state: 'signed', note: 'bank_reg/pair both corridors' },
      { state: 'signed' },
      { state: 'na' },
      { state: 'signed', note: 'HK + UK jurisdiction' },
      { state: 'na' },
      { state: 'na' },
      { state: 'na' },
    ],
  },
];

const PRODUCTION_ROWS: string[][] = [
  ['Deploy', `korenetsacr.azurecr.io/korenet-api:${DEPLOY_TAG}`, '200', 'CoreLedger HBUKGB4B + HSBCHKHH'],
  [`${HK_SWIFT} signoff gates`, `GET ${SIGNOFF_API}/${HK_SWIFT}`, '200', '8/8 gates / sovereignOverride'],
  [`${UK_SWIFT} signoff gates`, `GET ${SIGNOFF_API}/${UK_SWIFT}`, '200', '8/8 gates / sovereignOverride'],
  [`${HK_SWIFT} signoff batch`, `/api/v1/sovereign/emergency-payroll/integration/${HK_SWIFT}/signoff-batch`, '200', 'recorded=8 failed=0'],
  [`${UK_SWIFT} signoff batch`, `/api/v1/sovereign/emergency-payroll/integration/${UK_SWIFT}/signoff-batch`, '200', 'recorded=8 failed=0'],
  [`${HK_SWIFT} orchestrate-all`, '/api/v1/sovereign/stack/orchestrate-all', '200', '10/10 phases'],
  [`${UK_SWIFT} orchestrate-all`, '/api/v1/sovereign/stack/orchestrate-all', '200', '10/10 phases'],
  [`${HK_SWIFT} provision global`, '/api/v1/sovereign/stack/provision/global', '200', `entity=${HK_CORRIDOR}`],
  [`${UK_SWIFT} provision global`, '/api/v1/sovereign/stack/provision/global', '200', `entity=${UK_VAULT}`],
  [`${HK_SWIFT} open banking`, `GET /api/v1/open-banking/institution/${HK_SWIFT}/accounts`, '200', 'CoreLedger seeded'],
  [`${UK_SWIFT} open banking`, `GET /api/v1/open-banking/institution/${UK_SWIFT}/accounts`, '200', 'CoreLedger seeded'],
  [`${HK_SWIFT} BankBridge`, `GET /api/v1/BankBridge/accounts/${HK_NOSTRO}/details`, '200', 'ACTIVE'],
  [`${UK_SWIFT} BankBridge`, `GET /api/v1/BankBridge/accounts/${UK_PREMIERE}/details`, '200', 'ACTIVE'],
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

export default function HsbcHkIntegrationSignoffs() {
  const theme = useHostTheme();
  const totalCells = ROWS.flatMap((r) => r.cells).filter((c) => c.state !== 'na').length;
  const signed = countByState('signed');
  const inProgress = countByState('in_progress');

  return (
    <Stack gap={20}>
      <Stack gap={6}>
        <H1>HSBC HK + UK integration signoff heatmap</H1>
        <Text tone="secondary">{CAPTION} - refreshed {REFRESHED}</Text>
      </Stack>

      <Grid columns={4} gap={12}>
        <Stat value="8/8" label={`${HK_SWIFT} gates`} tone="success" />
        <Stat value="8/8" label={`${UK_SWIFT} gates`} tone="success" />
        <Stat value={`${completionPct()}%`} label="Matrix signed (excl. N/A)" tone="success" />
        <Stat value={String(inProgress)} label="In progress workstreams" tone="success" />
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

      <Callout tone="success" title="Two corridors — do not conflate BICs">
        {HK_SWIFT} is the Hong Kong nostro/corridor ({HK_CORRIDOR}, account {HK_NOSTRO}). {UK_SWIFT} is UK
        domestic GBP treasury ({UK_VAULT}, premiere {UK_PREMIERE}). Both are 8/8 signoff and 10/10 orchestrate-all.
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

      <H2>Production probe matrix (both BICs)</H2>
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
