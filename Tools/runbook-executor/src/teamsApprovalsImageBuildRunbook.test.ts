import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');

test('Teams approvals image build contract is build-only and source-bound', () => {
  const spec = fs.readFileSync(
    path.join(root, 'config', 'runbooks', 'RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml'),
    'utf8',
  );
  const workflow = fs.readFileSync(
    path.join(root, '.github', 'workflows', 'teams-approvals-image-build.yml'),
    'utf8',
  );

  expect(spec).toContain('deploysResources: false');
  expect(spec).toContain('sourceMustEqualMainHead: true');
  expect(spec).toContain('does not invoke or broaden .github/workflows/deploy-teams-approval-integration.yml');
  // Policy is github-hosted-default; the runner must still be explicit and statically resolvable.
  const runner = workflow.match(/^\s*runs-on:\s*(\S.*)$/m);
  expect(runner).not.toBeNull();
  expect(runner![1].trim()).not.toContain('${{');
  expect(workflow).toContain('id-token: write');
  expect(workflow).toContain('uses: azure/login@v2');
  expect(workflow).toContain("EXPECTED_CONFIRMATION: 'CONFIRM RUNBOOK EXECUTION: RB-TEAMS-APPROVALS-IMAGE-BUILD-001'");
  expect(workflow).toContain('test "${CONFIRMATION_PHRASE}" = "${EXPECTED_CONFIRMATION}"');
  expect(workflow).toContain('test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"');
  expect(workflow).toContain('dotnet restore "${TEST_PROJECT}" --locked-mode');
  expect(workflow).toContain('dotnet test "${TEST_PROJECT}" --configuration Release --no-restore');
  expect(workflow).toContain('--vulnerable --include-transitive --format json');
  expect(workflow.match(/--no-restore/g)).toHaveLength(3);
  expect(workflow).toContain('Vulnerable NuGet packages block Teams approvals host build');
  expect(workflow).toContain('--file "${DOCKERFILE}"');
  expect(workflow).not.toMatch(/no.?audit|audit.?suppress|NuGetAuditMode|NuGetAuditLevel/i);
  expect(workflow).not.toMatch(/kubectl|dotnet\s+ef|helm\s+(upgrade|install)|az\s+aks/i);
});

test('Teams approvals build receipt contains only the immutable dedicated host image', () => {
  const workflow = fs.readFileSync(
    path.join(root, '.github', 'workflows', 'teams-approvals-image-build.yml'),
    'utf8',
  );
  const script = fs.readFileSync(
    path.join(root, 'Scripts', 'rb_teams_approvals_image_build_001.py'),
    'utf8',
  );

  expect(workflow).toContain('"deploymentPerformed": False');
  expect(workflow).toContain('"movesMoney": False');
  expect(workflow).toContain('korenet/approvals-host');
  expect(workflow).toContain('APPROVALS_HOST_DIGEST="$(az acr repository show');
  expect(workflow).toContain('f"@{os.environ[\'APPROVALS_HOST_DIGEST\']}"');
  expect(script).toContain('BUILD_KORENET_APPROVALS_HOST_IMAGE');
  expect(script).toContain('APPROVALS_HOST_IMAGE_RE');
});

test('Teams approvals image build is registered, packaged, and freeze-safe', () => {
  const index = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8');
  const freeze = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'changeFreeze.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');

  expect(index).toContain("const TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID = 'RB-TEAMS-APPROVALS-IMAGE-BUILD-001'");
  expect(index).toContain('runbookId: TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain('runbookId === TEAMS_APPROVALS_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain("path.join('Scripts', 'rb_teams_approvals_image_build_001.py')");
  expect(freeze).toContain("'RB-TEAMS-APPROVALS-IMAGE-BUILD-001'");
  expect(dockerfile).toContain('COPY Scripts/rb_teams_approvals_image_build_001.py');
  expect(dockerfile).toContain('COPY config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml');
  expect(staging).toContain('Scripts/rb_teams_approvals_image_build_001.py');
  expect(staging).toContain('config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml');
});