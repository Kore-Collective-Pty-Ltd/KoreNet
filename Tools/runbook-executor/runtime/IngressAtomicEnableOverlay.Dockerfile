# Enables RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001 on the live executor build without rebuilding unrelated source.
# Baseline is the executor image running in akskoreneet on 2026-12-03 (card-authz-3755f6bb); its compiled
# registration is reused as-is and only the ingress adapter, its spec and the candidate receipt are replaced.
FROM korenetsacr.azurecr.io/mcp/runbook-executor@sha256:4f9f6e21bd7f9bfcd66e74e4bc6eb43f60d7f500c3699458b68e23358c9cba07

WORKDIR /app
COPY Scripts/rb_ingress_nginx_atomic_rollout_001.py ./Scripts/rb_ingress_nginx_atomic_rollout_001.py
COPY config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml ./config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml
COPY Receipts/ingress/20261202-ingress-atomic-candidate-verification.json ./Receipts/ingress/20261202-ingress-atomic-candidate-verification.json
ENV RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT=true

RUN node --check dist/index.js \
    && node -e "const assert=require('node:assert/strict');const fs=require('node:fs');const crypto=require('node:crypto');const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');assert.equal(hash('Scripts/rb_ingress_nginx_atomic_rollout_001.py'),'c6f3e2bd761e62f07bfee7587c60ac286f533daa70614507155bca922c1a8b36');assert.ok(fs.readFileSync('dist/index.js','utf8').includes('ingressAtomicRolloutRegistration'));const r=require('./dist/ingressAtomicRolloutRegistration').ingressAtomicRolloutRegistration();assert.equal(r.disabledForExecution,false);assert.equal(r.approvalEnvelopeRequired,true);assert.equal(r.pnrPreflightRequired,true);assert.equal(r.durableNonceRequired,true);assert.equal(r.executionIntentRequired,true);assert.equal(r.movesMoney,false);assert.equal(r.scriptPath,'Scripts/rb_ingress_nginx_atomic_rollout_001.py');console.log('Ingress registration enabled with all executor gates required: PASS')" \
    && PYTHONPATH=/app/Scripts python -B -c "import hashlib,pathlib;import rb_ingress_nginx_atomic_rollout_001 as r;receipt=hashlib.sha256(pathlib.Path('/app/Receipts/ingress/20261202-ingress-atomic-candidate-verification.json').read_bytes()).hexdigest();r.validate({'image':'korenetsacr.azurecr.io/ingress-nginx/controller@sha256:62ffd35ed81fa5e4bf6f7ecc711c44b7275bf10f0c2c244e193653fa4ebe6f1d','expectedCurrentImage':'registry.k8s.io/ingress-nginx/controller:v1.13.2','rollbackImage':'registry.k8s.io/ingress-nginx/controller@sha256:1f7eaeb01933e719c8a9f4acd8181e555e582330c7d50f24484fb64d2ba9b2ef','expectedDeploymentUid':'e8cb9ff8-bea2-4696-9187-4ef1ca9f1bd4','expectedGeneration':126,'verificationReceiptSha256':receipt,'executionIntentObject':dict(r.EXPECTED_INTENT)});print('Adapter import and parameter validation: PASS; no cluster calls; receipt',receipt)"
