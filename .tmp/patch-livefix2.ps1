# Patch all deployments using livefix1 to use livefix2
# nginx-unprivileged (livefix2) works with restricted security contexts

$newImage = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$oldTag = "livefix1"

Write-Host "Getting all deployments..."
$rawJson = kubectl get deployments -o json 2>&1
$allDeployments = $rawJson | ConvertFrom-Json

$updated = 0
$skipped = 0

foreach ($d in $allDeployments.items) {
    $name = $d.metadata.name
    $namespace = $d.metadata.namespace

    foreach ($c in $d.spec.template.spec.containers) {
        if ($c.image -match $oldTag) {
            $containerName = $c.name
            Write-Host "Patching $name / $containerName ..."
            kubectl set image deployment/$name "${containerName}=${newImage}" 2>&1
            $updated++
            break
        }
    }
}

Write-Host ""
Write-Host "Done. Updated: $updated deployments to livefix2"
