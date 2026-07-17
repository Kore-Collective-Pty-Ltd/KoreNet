#!/bin/bash

set -e

SUPERSONIC_ENV_VARS='
        - name: SUPERSONIC_ENABLED
          value: "true"
        - name: SUPERSONIC_PARALLEL_PROCESSING
          value: "true"
        - name: SUPERSONIC_BATCH_SIZE
          value: "1000"
        - name: SUPERSONIC_CACHE_ENABLED
          value: "true"
        - name: SUPERSONIC_COMPRESSION
          value: "true"
        - name: SUPERSONIC_ASYNC_OPERATIONS
          value: "true"
        - name: SUPERSONIC_PARALLEL_DOWNLOADS
          value: "8"
        - name: SUPERSONIC_PARALLEL_VALIDATIONS
          value: "16"'

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

should_inject_supersonic() {
    local file=$1
    local content=$(cat "$file")
    
    if ! echo "$content" | grep -q "kind: \(Deployment\|StatefulSet\)"; then
        return 1
    fi
    
    if echo "$content" | grep -q "SUPERSONIC_ENABLED"; then
        return 1
    fi
    
    if echo "$content" | grep -qiE "(validator|bridge|bitcoin|ethereum|blockchain|node|tron|bsc|polygon|avalanche|arbitrum|korechain|atomic|flash|swap|koresafe|vale)"; then
        return 0
    fi
    
    return 1
}

inject_supersonic() {
    local file=$1
    log "Injecting Supersonic into: $file"
    
    local tmpfile=$(mktemp)
    
    awk -v supersonic="$SUPERSONIC_ENV_VARS" '
        /env:/ { in_env=1 }
        in_env && /resources:/ {
            print supersonic
            in_env=0
        }
        { print }
    ' "$file" > "$tmpfile"
    
    if grep -q "SUPERSONIC_ENABLED" "$tmpfile"; then
        mv "$tmpfile" "$file"
        log "✓ Supersonic injected successfully"
        return 0
    else
        rm "$tmpfile"
        log "✗ Failed to inject Supersonic (no env section found)"
        return 1
    fi
}

main() {
    local target="${1:-.}"
    local count=0
    
    log "Starting automatic Supersonic injection..."
    log "Target: $target"
    
    while IFS= read -r file; do
        if should_inject_supersonic "$file"; then
            if inject_supersonic "$file"; then
                ((count++))
            fi
        fi
    done < <(find "$target" -type f \( -name "*.yaml" -o -name "*.yml" \) 2>/dev/null)
    
    log "Completed! Injected Supersonic into $count files"
}

if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    main "$@"
fi
