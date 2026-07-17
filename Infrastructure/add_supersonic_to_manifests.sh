#!/bin/bash
# add_supersonic_to_manifests.sh
# Add Supersonic optimization to all manifest deployments

set -e

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

add_supersonic_to_manifest() {
    local manifest_file=$1
    local module_name=$(basename $(dirname $(dirname $manifest_file)))
    
    if grep -q "SUPERSONIC_ENABLED" "$manifest_file"; then
        log "Skipping $module_name - Supersonic already configured"
        return
    fi
    
    log "Adding Supersonic to $module_name manifest..."
    
    # Add Supersonic environment variables before resources section
    sed -i '/env:/,/resources:/{
        /resources:/i\        - name: SUPERSONIC_ENABLED\n          value: "true"\n        - name: SUPERSONIC_PARALLEL_PROCESSING\n          value: "true"\n        - name: SUPERSONIC_BATCH_SIZE\n          value: "1000"\n        - name: SUPERSONIC_CACHE_ENABLED\n          value: "true"\n        - name: SUPERSONIC_COMPRESSION\n          value: "true"\n        - name: SUPERSONIC_ASYNC_OPERATIONS\n          value: "true"
    }' "$manifest_file" 2>/dev/null || log "Warning: Could not add to $module_name (continuing)"
}

log "Starting Supersonic optimization for manifests..."

for manifest in $(find manifests -name "deployment.yaml"); do
    add_supersonic_to_manifest "$manifest"
done

log "Supersonic optimization added to all manifest deployments!"
