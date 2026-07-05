#!/bin/bash

set -e

CHARTS_DIR="Infrastructure/helm/generated-manifests/korenet-umbrella/charts"

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

add_supersonic_to_deployment() {
    local deployment_file=$1
    local chart_name=$(basename $(dirname $(dirname $deployment_file)))
    
    if [ ! -f "$deployment_file" ]; then
        log "Skipping $chart_name - deployment file not found"
        return
    fi
    
    if grep -q "SUPERSONIC_ENABLED" "$deployment_file"; then
        log "Skipping $chart_name - Supersonic already configured"
        return
    fi
    
    log "Adding Supersonic to $chart_name..."
    
    if grep -q "env:" "$deployment_file"; then
        sed -i '/env:/,/resources:/{
            /resources:/i\        - name: SUPERSONIC_ENABLED\n          value: "true"\n        - name: SUPERSONIC_PARALLEL_PROCESSING\n          value: "true"\n        - name: SUPERSONIC_BATCH_SIZE\n          value: "1000"\n        - name: SUPERSONIC_CACHE_ENABLED\n          value: "true"\n        - name: SUPERSONIC_COMPRESSION\n          value: "true"\n        - name: SUPERSONIC_ASYNC_OPERATIONS\n          value: "true"
        }' "$deployment_file" 2>/dev/null || log "Warning: Could not add to $chart_name (continuing)"
    else
        log "No env section found in $chart_name, skipping"
    fi
}

log "Starting Supersonic optimization deployment..."

for chart_dir in $CHARTS_DIR/*/; do
    chart_name=$(basename "$chart_dir")
    deployment_file="${chart_dir}templates/deployment.yaml"
    
    if [ -f "$deployment_file" ]; then
        add_supersonic_to_deployment "$deployment_file"
    fi
done

log "Supersonic optimization added to all applicable charts!"
