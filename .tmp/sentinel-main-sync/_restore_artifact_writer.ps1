# Restore Artifact Writer Service
# Incident: artifact-writer pods in ImagePullBackOff → gRPC disconnected → all-zeros artifactId
# → integrity verification fails → RAIL_DISPATCH blocked → UETRs stuck in Pending
#
# Run this after confirming ACR credentials/image are available.

$ErrorActionPreference = "Continue"
$NS         = "default"
$REGISTRY   = "korenetsacr"
$IMAGE_REPO = "korenet/artifact-writer"
$IMAGE_TAG  = "7.7.7"
$FULL_IMAGE = "$REGISTRY.azurecr.io/${IMAGE_REPO}:${IMAGE_TAG}"
$MANIFEST   = "_manifests\artifact-writer.yaml"

Write-Host ""
Write-Host "=== Artifact Writer Connectivity Restoration ==="
Write-Host "Image : $FULL_IMAGE"
Write-Host "NS    : $NS"
Write-Host ""

# ── Step 1: Check ACR — does the image tag exist? ────────────────────────────
Write-Host "[STEP 1] Checking ACR for image availability..."
$acrCheck = az acr repository show-tags `
    --name $REGISTRY `
    --repository $IMAGE_REPO `
    --query "[?@=='$IMAGE_TAG']" `
    --output tsv 2>&1

if ($acrCheck -match $IMAGE_TAG) {
    Write-Host "  [OK] Image $FULL_IMAGE confirmed in ACR"
} else {
    Write-Host "  [WARN] Tag '$IMAGE_TAG' not found for $IMAGE_REPO — listing available tags:"
    az acr repository show-tags --name $REGISTRY --repository $IMAGE_REPO --output table 2>&1
    Write-Host ""
    Write-Host "  [ACTION REQUIRED] The image is not in ACR. Options:"
    Write-Host "    1. Trigger the CI pipeline to build and push korenet/artifact-writer:7.7.7"
    Write-Host "    2. Run: az acr build --registry $REGISTRY --image ${IMAGE_REPO}:${IMAGE_TAG} ..."
    Write-Host "    3. Import from a known-good registry source"
    Write-Host ""
    Write-Host "  Aborting — cannot restore without valid image."
    exit 1
}

# ── Step 2: Check acr-secret is current ──────────────────────────────────────
Write-Host ""
Write-Host "[STEP 2] Verifying acr-secret (image pull secret)..."
$secretAge = kubectl -n $NS get secret acr-secret `
    -o jsonpath="{.metadata.creationTimestamp}" 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  [OK] acr-secret exists (created: $secretAge)"
} else {
    Write-Host "  [WARN] acr-secret not found — image pulls will fail regardless of ACR availability"
    Write-Host "  To refresh: az aks update-credentials or recreate the secret:"
    Write-Host "    \$passwd = az acr credential show --name $REGISTRY --query 'passwords[0].value' -o tsv"
    Write-Host "    kubectl -n $NS create secret docker-registry acr-secret \"
    Write-Host "      --docker-server=${REGISTRY}.azurecr.io \"
    Write-Host "      --docker-username=$REGISTRY \"
    Write-Host "      --docker-password=`$passwd --dry-run=client -o yaml | kubectl apply -f -"
}

# ── Step 3: Re-apply the manifest (restores correct image, replaces stub) ─────
Write-Host ""
Write-Host "[STEP 3] Applying artifact-writer manifest ($MANIFEST)..."
kubectl apply -f $MANIFEST -n $NS 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [ERROR] kubectl apply failed (exit $LASTEXITCODE)"
    exit 1
}
Write-Host "  [OK] Manifest applied"

# ── Step 4: Force a rollout restart to clear any stuck pod state ──────────────
Write-Host ""
Write-Host "[STEP 4] Forcing rollout restart..."
kubectl -n $NS rollout restart deployment/artifact-writer 2>&1
Start-Sleep -Seconds 3

# ── Step 5: Wait for rollout ──────────────────────────────────────────────────
Write-Host ""
Write-Host "[STEP 5] Waiting for rollout (timeout 300s)..."
kubectl -n $NS rollout status deployment/artifact-writer --timeout=300s 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [ERROR] Rollout did not complete in time"
    Write-Host "  Checking pod events for ImagePullBackOff..."
    kubectl -n $NS describe deployment artifact-writer 2>&1 | Select-String -Pattern "Image|Pull|Error|Failed" | Select-Object -First 20
    kubectl -n $NS get pods -l app.kubernetes.io/name=artifact-writer -o wide 2>&1
    exit 1
}
Write-Host "  [OK] artifact-writer rolled out successfully"

# ── Step 6: Verify pods and gRPC port ────────────────────────────────────────
Write-Host ""
Write-Host "[STEP 6] Pod status..."
kubectl -n $NS get pods -l app.kubernetes.io/name=artifact-writer -o wide 2>&1

Write-Host ""
Write-Host "[STEP 6b] Checking gRPC readiness (port 50051)..."
$podName = kubectl -n $NS get pods -l app.kubernetes.io/name=artifact-writer `
    -o jsonpath="{.items[0].metadata.name}" 2>&1
if ($podName) {
    kubectl -n $NS exec $podName -- sh -c "nc -z localhost 50051 && echo 'gRPC port OPEN' || echo 'gRPC port NOT READY'" 2>&1
} else {
    Write-Host "  [WARN] No pods found yet"
}

# ── Step 7: Verify callers can reach the service ─────────────────────────────
Write-Host ""
Write-Host "[STEP 7] Service endpoint check (artifact-writer ClusterIP)..."
kubectl -n $NS get service artifact-writer -o wide 2>&1

# ── Step 8: Tail logs ────────────────────────────────────────────────────────
Write-Host ""
Write-Host "[STEP 8] Recent artifact-writer logs (last 40 lines)..."
kubectl -n $NS logs deployment/artifact-writer --tail=40 2>&1

Write-Host ""
Write-Host "=== Restoration complete ==="
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Verify ARTIFACT_WRITE_ENABLED=true in vault-execution-grpc, movement-orchestrator,"
Write-Host "     korechain-broadcaster, and paired-wallet-service deployments"
Write-Host "  2. Trigger a test payment — artifactId must be non-zero"
Write-Host "  3. Confirm integrity verification returns verified: true"
Write-Host "  4. Confirm RAIL_DISPATCH unblocks and UETRs advance from Pending"
