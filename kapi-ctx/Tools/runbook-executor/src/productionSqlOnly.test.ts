import fs from 'node:fs';
import path from 'node:path';
import ts from 'typescript';

const root = path.resolve(__dirname, '..');
const forbidden = new Set(['pg', 'pg-native', 'postgres', '@types/pg']);

test('executor manifest and lockfile contain no PostgreSQL dependency', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
  for (const group of ['dependencies', 'devDependencies', 'optionalDependencies']) {
    for (const name of Object.keys(manifest[group] ?? {})) expect(forbidden.has(name)).toBe(false);
  }
  const lock = JSON.parse(fs.readFileSync(path.join(root, 'package-lock.json'), 'utf8'));
  const postgresPackages = Object.keys(lock.packages ?? {}).filter(name =>
    /(?:^|\/)node_modules\/(?:pg|pg-native|postgres|@types\/pg)$/.test(name));
  expect(postgresPackages).toEqual([]);
});

test('production TypeScript cannot import legacy persistence drivers', () => {
  const failures: string[] = [];
  function walk(folder: string): void {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      const file = path.join(folder, entry.name);
      if (entry.isDirectory()) { walk(file); continue; }
      if (!file.endsWith('.ts') || file.endsWith('.test.ts')) continue;
      const source = ts.createSourceFile(file, fs.readFileSync(file, 'utf8'),
        ts.ScriptTarget.Latest, true);
      function visit(node: ts.Node): void {
        if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier)
          && forbidden.has(node.moduleSpecifier.text)) failures.push(file);
        if (ts.isCallExpression(node)
          && (node.expression.getText(source) === 'require'
            || node.expression.kind === ts.SyntaxKind.ImportKeyword)
          && node.arguments.length === 1 && ts.isStringLiteral(node.arguments[0])
          && forbidden.has(node.arguments[0].text)) failures.push(file);
        ts.forEachChild(node, visit);
      }
      visit(source);
    }
  }
  walk(path.join(root, 'src'));
  expect(failures).toEqual([]);
});

test('canonical production image does not install legacy Python drivers', () => {
  const dockerfile = fs.readFileSync(path.join(root, 'Dockerfile'), 'utf8');
  expect(dockerfile).not.toMatch(/pip3?\s+install[^\n]*(?:psycopg|psycopg2)/);
  expect(dockerfile).toContain("find_spec('psycopg') is None");
  expect(dockerfile).toContain("find_spec('psycopg2') is None");
  expect(dockerfile).toContain('pyodbc');
});

test('Python SQL driver verification runs after native ODBC installation', () => {
  const dockerfile = fs.readFileSync(path.join(root, 'Dockerfile'), 'utf8');
  const nativeInstall = dockerfile.indexOf('install -y --no-install-recommends msodbcsql18');
  const verification = dockerfile.indexOf('import pyodbc');
  expect(nativeInstall).toBeGreaterThanOrEqual(0);
  expect(verification).toBeGreaterThan(nativeInstall);
});

test('one-time historical copy adapters are isolated outside production compilation', () => {
  for (const name of ['executorPersistenceCopy.ts', 'executorPersistenceCopyDrivers.ts']) {
    expect(fs.existsSync(path.join(root, 'src', name))).toBe(false);
  }
  const config = JSON.parse(fs.readFileSync(path.join(root, 'tsconfig.json'), 'utf8'));
  expect(config.include).toEqual(['src/**/*']);
  expect(config.compilerOptions.rootDir).toBe('./src');
  const context = fs.readFileSync(path.join(root, 'Dockerfile.merged.dockerignore'), 'utf8');
  expect(context).not.toContain('!Tools/mssql-migration/');
});
