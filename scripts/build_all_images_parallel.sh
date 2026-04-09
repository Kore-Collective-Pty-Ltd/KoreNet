#!/bin/bash
set -e

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
CONCURRENCY=10
BUILD_LOG_DIR="/tmp/korenet_builds"

mkdir -p "$BUILD_LOG_DIR"

echo "=============================================================="
echo "KoreNet Parallel Docker Build"
echo "Version: $VERSION | Registry: $REGISTRY | Concurrency: $CONCURRENCY"
echo "=============================================================="

MODULES=$(find . -maxdepth 1 -type d -name "*.Module" | sed 's|^\./||' | sort)
TOTAL=$(echo "$MODULES" | wc -l)

echo "Found $TOTAL modules to build"
echo ""

build_module() {
    local module_dir=$1
    local module_name=$(echo $module_dir | sed 's/\.Module$//' | tr '[:upper:]' '[:lower:]' | sed 's/\./-/g')
    local image_name="$REGISTRY/$module_name:$VERSION"
    local log_file="$BUILD_LOG_DIR/${module_name}.log"
    
    echo "[START] Building $module_name..." | tee -a "$log_file"
    
    if docker build -t "$image_name" -f "$module_dir/Dockerfile" . >> "$log_file" 2>&1; then
        echo "[✓] Built $image_name" | tee -a "$log_file"
        return 0
    else
        echo "[✗] Failed to build $module_name (see $log_file)" | tee -a "$log_file"
        return 1
    fi
}

export -f build_module
export VERSION REGISTRY BUILD_LOG_DIR

echo "$MODULES" | xargs -P $CONCURRENCY -I {} bash -c 'build_module "$@"' _ {}

echo ""
echo "=============================================================="
echo "Build Summary"
echo "=============================================================="

SUCCESS_COUNT=$(grep -l "\[✓\]" "$BUILD_LOG_DIR"/*.log 2>/dev/null | wc -l)
FAILURE_COUNT=$(grep -l "\[✗\]" "$BUILD_LOG_DIR"/*.log 2>/dev/null | wc -l)

echo "✓ Successful builds: $SUCCESS_COUNT"
echo "✗ Failed builds: $FAILURE_COUNT"
echo ""

if [ $FAILURE_COUNT -gt 0 ]; then
    echo "Failed modules:"
    grep "\[✗\]" "$BUILD_LOG_DIR"/*.log | sed 's|.*BUILD_LOG_DIR/||' | sed 's|\.log:.*||' | sort | uniq
    echo ""
    echo "Check logs in: $BUILD_LOG_DIR"
fi

echo "=============================================================="
echo "Next step: Push images with ./scripts/push_all_images_parallel.sh"
echo "=============================================================="
