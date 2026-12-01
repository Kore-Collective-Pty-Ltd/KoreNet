FROM korenetsacr.azurecr.io/mcp/runbook-executor@sha256:952a0b498d3ffad0b62c66dad592fbefa333532528630c022fc8558ea3712d7e AS reviewed-helper
FROM korenetsacr.azurecr.io/mcp/runbook-executor@sha256:0509efe0f61dcaf1ae0e96e0bd0f89f8c57e98de794629260f3e4ccac8718b8c AS baseline

FROM baseline AS helper-compatibility
COPY --from=reviewed-helper /app/Scripts/rb_gadget_portal_rollout_001.py /tmp/investec-reviewed-helper.py
RUN python -B -c "import ast,pathlib;old=ast.parse(pathlib.Path('/tmp/investec-reviewed-helper.py').read_text());new=ast.parse(pathlib.Path('/app/Scripts/rb_gadget_portal_rollout_001.py').read_text());names=('RunbookError','fingerprint','command','patch_resource','ready','unmanaged');select=lambda tree:{node.name:ast.dump(node,include_attributes=False) for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names};assert select(old)==select(new) and len(select(new))==6,'Shared rollout helper semantics changed; review required';namespace=lambda tree:[node.value.value for node in tree.body if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant) and any(isinstance(target,ast.Name) and target.id=='NAMESPACE' for target in node.targets)];assert namespace(old)==namespace(new)==['default'];pathlib.Path('/tmp/investec-helper-compatibility.txt').write_text('PASS');print('Six shared helper AST contracts and fixed namespace: PASS')"

FROM node:20-bookworm-slim AS registration
WORKDIR /registration
COPY overlay-tools/typescript/ ./node_modules/typescript/
COPY Tools/runbook-executor/runtime/prepareIngressAtomicRegistration.cjs ./
COPY Tools/runbook-executor/runtime/prepareIngressAtomicRegistration.test.cjs ./
COPY overlay-source/index.js ./source-index.js
COPY --from=baseline /app/dist/index.js ./baseline-index.js
RUN INGRESS_REGISTRATION_TEST_BASELINE=baseline-index.js \
    INGRESS_REGISTRATION_TEST_COMPILED=source-index.js \
    INGRESS_REGISTRATION_TEST_PROFILE=InvestecDiagnosticCurrent \
    node --test prepareIngressAtomicRegistration.test.cjs \
    && node prepareIngressAtomicRegistration.cjs baseline-index.js source-index.js output InvestecDiagnosticCurrent

FROM baseline
WORKDIR /app
COPY --from=helper-compatibility /tmp/investec-helper-compatibility.txt ./runtime/investec-helper-compatibility.txt
COPY --from=registration /registration/output/index.js ./dist/index.js
COPY --from=registration /registration/output/provenance.json ./runtime/investec-diagnostic-registration.provenance.json
COPY overlay-source/investecPbDiagnosticRolloutRegistration.js ./dist/investecPbDiagnosticRolloutRegistration.js
COPY Scripts/rb_investec_pb_diagnostic_rollout_001.py ./Scripts/rb_investec_pb_diagnostic_rollout_001.py
COPY config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml ./config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml
COPY config/releases/investec-pb-diagnostic.v1.json ./config/releases/investec-pb-diagnostic.v1.json
ENV RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT=true
RUN node --check dist/index.js \
    && node -e "const assert=require('node:assert/strict');const fs=require('node:fs');const crypto=require('node:crypto');const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');assert.equal(hash('Scripts/rb_gadget_portal_rollout_001.py'),'e8a73bb6a92659dcc4e4378e6bde9eef61555672e115d5b0ad59edbabeeb581f');const p=require('./runtime/investec-diagnostic-registration.provenance.json');assert.equal(p.originalControllerRecoverableByteForByte,true);assert.equal(p.sharedGateLogicModified,false);assert.equal(p.rbacModified,false);const r=require('./dist/investecPbDiagnosticRolloutRegistration').investecPbDiagnosticRolloutRegistration();assert.equal(r.disabledForExecution,false);assert.equal(r.approvalEnvelopeRequired,true);assert.equal(r.pnrPreflightRequired,true);" \
    && PYTHONPATH=/app/Scripts python -B -c "import json;import rb_investec_pb_diagnostic_rollout_001 as r; p={'image':r.CANDIDATE_IMAGE,'expectedCurrentImage':r.PARENT_IMAGE,'expectedDeploymentUid':r.DEPLOYMENT_UID,'expectedGeneration':34,'expectedSpecSha256':'0'*64,'verificationReceiptSha256':r.fingerprint(json.loads(r.EVIDENCE.read_text())),'executionIntentObject':r.INTENT};r.validate(p);print('Fixed-target Investec handler import and evidence validation: PASS; no cluster or bank calls')"
