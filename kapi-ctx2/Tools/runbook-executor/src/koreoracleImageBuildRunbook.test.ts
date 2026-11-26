import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');

test('KoreOracle image build contract is build-only and source-bound', () => {
  const spec = fs.readFileSync(
    path.join(root, 'config', 'runbooks', 'RB-KOREORACLE-IMAGE-BUILD-001.yaml'),
    'utf8',
  );
  const workflow = fs.readFileSync(
    path.join(root, '.github', 'workflows', 'koreoracle-image-build.yml'),
    'utf8',
  );

  expect(spec).toContain('deploysResources: false');
  expect(spec).toContain('sourceMustEqualMainHead: true');
  expect(spec).toContain('deployment remains exclusively under RB-KOREORACLE-REPAIR-001');
  expect(workflow).toContain('test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"');
  expect(workflow).toContain('--file KoreOracle.Module/Dockerfile "${BACKEND_CONTEXT}"');
  expect(workflow).toContain('--file Dockerfile Tools/mcp-koreoracle-server');
  expect(workflow).toContain('dotnet test tests/KoreOracle.Module.Tests/KoreOracle.Module.Tests.csproj');
  expect(workflow).toContain('--vulnerable --include-transitive --format json');
  expect(workflow).toContain('Vulnerable NuGet packages block KoreOracle build');
  expect(workflow).toContain('npm test -- --runInBand');
  expect(workflow).toContain('npm run typecheck');
  expect(workflow).toContain('npm audit --omit=dev --audit-level=high');
  expect(workflow).not.toMatch(/kubectl|helm\s+(upgrade|install)|az\s+aks/i);
});

test('KoreOracle build receipt contains only immutable backend and MCP images', () => {
  const workflow = fs.readFileSync(
    path.join(root, '.github', 'workflows', 'koreoracle-image-build.yml'),
    'utf8',
  );
  const script = fs.readFileSync(
    path.join(root, 'Scripts', 'rb_koreoracle_image_build_001.py'),
    'utf8',
  );

  expect(workflow).toContain('"deploymentPerformed": False');
  expect(workflow).toContain('"movesMoney": False');
  expect(script).toContain('BUILD_KOREORACLE_BACKEND_AND_MCP_IMAGES');
  expect(script).toContain('BACKEND_IMAGE_RE');
  expect(script).toContain('MCP_IMAGE_RE');
});

test('KoreOracle image build is registered, packaged, and freeze-safe', () => {
  const index = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8');
  const freeze = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'changeFreeze.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');

  expect(index).toContain("const KOREORACLE_IMAGE_BUILD_RUNBOOK_ID = 'RB-KOREORACLE-IMAGE-BUILD-001'");
  expect(index).toContain('runbookId: KOREORACLE_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain('runbookId === KOREORACLE_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain("path.join('Scripts', 'rb_koreoracle_image_build_001.py')");
  expect(freeze).toContain("'RB-KOREORACLE-IMAGE-BUILD-001'");
  expect(dockerfile).toContain('COPY Scripts/rb_koreoracle_image_build_001.py');
  expect(dockerfile).toContain('COPY config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml');
  expect(staging).toContain('Scripts/rb_koreoracle_image_build_001.py');
  expect(staging).toContain('config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml');
});
