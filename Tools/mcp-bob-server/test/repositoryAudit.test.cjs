const {test}=require('node:test');
const assert=require('node:assert/strict');
const {projectReferences,reviewMarkers}=require('../dist/repositoryAudit');
test('extracts actual XML references, including groups and escaped paths',()=>{
  assert.deepEqual(projectReferences('<Project><ItemGroup><ProjectReference Include="../A/A.csproj"/><ProjectReference Include="../B&amp;C/B.csproj"/></ItemGroup></Project>'),['../A/A.csproj','../B&C/B.csproj']);
});
test('markers remain review candidates and never expose source lines',()=>{
  const hits=reviewMarkers('services/example/app.py','raise NotImplementedError\n# TODO: finish');
  assert.equal(hits.length,2); assert.ok(hits.every(hit=>hit.classification==='REVIEW_REQUIRED'));
  assert.equal(hits[0].line,1); assert.equal(hits[0].reference,undefined);
});
test('tests and fixtures do not become production stub findings',()=>{
  assert.deepEqual(reviewMarkers('tests/example.py','raise NotImplementedError'),[]);
  assert.deepEqual(reviewMarkers('src/example.test.ts','// TODO'),[]);
});