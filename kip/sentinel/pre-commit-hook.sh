#!/bin/bash

# KIP Sentinel - Pre-commit Hook for Production Failure Prevention
# This hook prevents merge conflicts, validates code quality, and ensures security compliance

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[SENTINEL] $1${NC}"; }
success() { echo -e "${GREEN}[SENTINEL] ✓ $1${NC}"; }
warning() { echo -e "${YELLOW}[SENTINEL] ⚠ $1${NC}"; }
error() { echo -e "${RED}[SENTINEL] ✗ $1${NC}"; }

# Configuration
CONFLICT_MARKERS=("<<<<<<< " "=======" ">>>>>>> ")
SECURITY_PATTERNS=("password\s*=" "secret\s*=" "api_key\s*=" "private_key" "-----BEGIN.*PRIVATE KEY")
MAX_FILE_SIZE=10485760  # 10MB
EXCLUDE_DIRS=(".git" "node_modules" ".venv" "__pycache__" "bin" "obj")

# Check for merge conflict markers
check_conflict_markers() {
    log "Checking for merge conflict markers..."
    
    local files_with_conflicts=()
    
    # Get staged files
    while IFS= read -r -d '' file; do
        if [[ -f "$file" ]]; then
            for marker in "${CONFLICT_MARKERS[@]}"; do
                if grep -q "$marker" "$file"; then
                    files_with_conflicts+=("$file")
                    break
                fi
            done
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#files_with_conflicts[@]} -gt 0 ]]; then
        error "Merge conflict markers found in the following files:"
        for file in "${files_with_conflicts[@]}"; do
            error "  - $file"
            grep -n "${CONFLICT_MARKERS[0]}\|${CONFLICT_MARKERS[1]}\|${CONFLICT_MARKERS[2]}" "$file" | head -5
        done
        error "Please resolve all merge conflicts before committing."
        return 1
    fi
    
    success "No merge conflict markers found"
    return 0
}

# Check for sensitive information
check_sensitive_data() {
    log "Scanning for sensitive information..."
    
    local files_with_secrets=()
    
    while IFS= read -r -d '' file; do
        if [[ -f "$file" && $(stat -c%s "$file") -lt $MAX_FILE_SIZE ]]; then
            for pattern in "${SECURITY_PATTERNS[@]}"; do
                if grep -iE "$pattern" "$file" >/dev/null 2>&1; then
                    files_with_secrets+=("$file")
                    break
                fi
            done
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#files_with_secrets[@]} -gt 0 ]]; then
        error "Potential sensitive data found in the following files:"
        for file in "${files_with_secrets[@]}"; do
            error "  - $file"
            grep -inE "$(IFS='|'; echo "${SECURITY_PATTERNS[*]}")" "$file" | head -3
        done
        error "Please remove sensitive data and use Vault for secrets."
        return 1
    fi
    
    success "No sensitive data detected"
    return 0
}

# Validate file sizes
check_file_sizes() {
    log "Checking file sizes..."
    
    local large_files=()
    
    while IFS= read -r -d '' file; do
        if [[ -f "$file" ]]; then
            local file_size=$(stat -c%s "$file")
            if [[ $file_size -gt $MAX_FILE_SIZE ]]; then
                large_files+=("$file ($(($file_size / 1024 / 1024))MB)")
            fi
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#large_files[@]} -gt 0 ]]; then
        warning "Large files detected (>10MB):"
        for file in "${large_files[@]}"; do
            warning "  - $file"
        done
        warning "Consider using Git LFS for large files."
    else
        success "File size check passed"
    fi
    
    return 0
}

# Check code quality for .NET projects
check_dotnet_quality() {
    log "Checking .NET code quality..."
    
    local dotnet_files=()
    while IFS= read -r -d '' file; do
        if [[ "$file" =~ \.(cs|csproj|sln)$ ]]; then
            dotnet_files+=("$file")
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#dotnet_files[@]} -eq 0 ]]; then
        log "No .NET files to check"
        return 0
    fi
    
    # Check if dotnet is available
    if ! command -v dotnet &> /dev/null; then
        warning ".NET SDK not found, skipping .NET quality checks"
        return 0
    fi
    
    # Find solution or project files
    local project_file=""
    for file in "${dotnet_files[@]}"; do
        if [[ "$file" =~ \.sln$ ]]; then
            project_file="$file"
            break
        elif [[ "$file" =~ \.csproj$ ]]; then
            project_file="$file"
        fi
    done
    
    if [[ -n "$project_file" ]]; then
        log "Running dotnet build on $project_file"
        if ! dotnet build "$project_file" --no-restore --verbosity quiet; then
            error ".NET build failed"
            return 1
        fi
        success ".NET build passed"
    fi
    
    return 0
}

# Validate JSON/YAML files
check_json_yaml() {
    log "Validating JSON/YAML files..."
    
    local invalid_files=()
    
    while IFS= read -r -d '' file; do
        if [[ "$file" =~ \.(json|yaml|yml)$ && -f "$file" ]]; then
            case "$file" in
                *.json)
                    if ! python3 -m json.tool "$file" >/dev/null 2>&1; then
                        invalid_files+=("$file (invalid JSON)")
                    fi
                    ;;
                *.yaml|*.yml)
                    if command -v yq &> /dev/null; then
                        if ! yq eval '.' "$file" >/dev/null 2>&1; then
                            invalid_files+=("$file (invalid YAML)")
                        fi
                    elif command -v python3 &> /dev/null; then
                        if ! python3 -c "import yaml; yaml.safe_load(open('$file'))" 2>/dev/null; then
                            invalid_files+=("$file (invalid YAML)")
                        fi
                    fi
                    ;;
            esac
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#invalid_files[@]} -gt 0 ]]; then
        error "Invalid JSON/YAML files found:"
        for file in "${invalid_files[@]}"; do
            error "  - $file"
        done
        return 1
    fi
    
    success "JSON/YAML validation passed"
    return 0
}

# Check for TODO/FIXME comments in production code
check_todo_fixme() {
    log "Checking for TODO/FIXME comments..."
    
    local files_with_todos=()
    
    while IFS= read -r -d '' file; do
        if [[ -f "$file" && "$file" =~ \.(cs|js|ts|py|go|java|cpp|c|h)$ ]]; then
            if grep -iE "(TODO|FIXME|HACK|XXX)" "$file" >/dev/null 2>&1; then
                local todo_count=$(grep -icE "(TODO|FIXME|HACK|XXX)" "$file")
                files_with_todos+=("$file ($todo_count items)")
            fi
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#files_with_todos[@]} -gt 0 ]]; then
        warning "Files with TODO/FIXME comments:"
        for file in "${files_with_todos[@]}"; do
            warning "  - $file"
        done
        warning "Consider addressing these before production deployment."
    else
        success "No TODO/FIXME comments found"
    fi
    
    return 0
}

# Validate Kubernetes manifests
check_kubernetes_manifests() {
    log "Validating Kubernetes manifests..."
    
    local k8s_files=()
    while IFS= read -r -d '' file; do
        if [[ "$file" =~ \.(yaml|yml)$ && -f "$file" ]]; then
            # Check if it's a Kubernetes manifest
            if grep -q "apiVersion\|kind:" "$file"; then
                k8s_files+=("$file")
            fi
        fi
    done < <(git diff --cached --name-only -z)
    
    if [[ ${#k8s_files[@]} -eq 0 ]]; then
        log "No Kubernetes manifests to validate"
        return 0
    fi
    
    if ! command -v kubectl &> /dev/null; then
        warning "kubectl not found, skipping Kubernetes manifest validation"
        return 0
    fi
    
    local invalid_manifests=()
    for file in "${k8s_files[@]}"; do
        if ! kubectl apply --dry-run=client -f "$file" >/dev/null 2>&1; then
            invalid_manifests+=("$file")
        fi
    done
    
    if [[ ${#invalid_manifests[@]} -gt 0 ]]; then
        error "Invalid Kubernetes manifests:"
        for file in "${invalid_manifests[@]}"; do
            error "  - $file"
        done
        return 1
    fi
    
    success "Kubernetes manifest validation passed"
    return 0
}

# Check commit message format
check_commit_message() {
    log "Checking commit message format..."
    
    # Get the commit message
    local commit_msg_file="$1"
    local commit_msg=$(cat "$commit_msg_file")
    
    # Check if commit message follows conventional commits format
    if [[ ! "$commit_msg" =~ ^(feat|fix|docs|style|refactor|test|chore|perf|ci|build|revert)(\(.+\))?: .+ ]]; then
        error "Commit message does not follow conventional commits format"
        error "Expected format: type(scope): description"
        error "Types: feat, fix, docs, style, refactor, test, chore, perf, ci, build, revert"
        error "Current message: $commit_msg"
        return 1
    fi
    
    # Check minimum length
    if [[ ${#commit_msg} -lt 10 ]]; then
        error "Commit message too short (minimum 10 characters)"
        return 1
    fi
    
    success "Commit message format is valid"
    return 0
}

# Log to KoreChain audit
log_to_korechain() {
    local event_type="$1"
    local status="$2"
    local details="$3"
    
    # Create audit event
    local timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    local commit_hash=$(git rev-parse HEAD 2>/dev/null || echo "pending")
    local author=$(git config user.name 2>/dev/null || echo "unknown")
    local email=$(git config user.email 2>/dev/null || echo "unknown")
    
    local audit_event=$(cat <<EOF
{
  "timestamp": "$timestamp",
  "event_type": "$event_type",
  "status": "$status",
  "commit_hash": "$commit_hash",
  "author": "$author",
  "email": "$email",
  "details": "$details",
  "module": "sentinel",
  "version": "1.0.0"
}
EOF
)
    
    # Store audit event (in production, this would integrate with KoreChain)
    local audit_dir=".git/kip-audit"
    mkdir -p "$audit_dir"
    echo "$audit_event" >> "$audit_dir/sentinel-$(date +%Y%m%d).log"
    
    log "Audit event logged to KoreChain"
}

# Main execution
main() {
    local exit_code=0
    local failed_checks=()
    
    log "KIP Sentinel pre-commit validation starting..."
    
    # Run all checks
    if ! check_conflict_markers; then
        failed_checks+=("merge-conflicts")
        exit_code=1
    fi
    
    if ! check_sensitive_data; then
        failed_checks+=("sensitive-data")
        exit_code=1
    fi
    
    check_file_sizes  # Warning only
    
    if ! check_dotnet_quality; then
        failed_checks+=("dotnet-quality")
        exit_code=1
    fi
    
    if ! check_json_yaml; then
        failed_checks+=("json-yaml-validation")
        exit_code=1
    fi
    
    check_todo_fixme  # Warning only
    
    if ! check_kubernetes_manifests; then
        failed_checks+=("k8s-manifests")
        exit_code=1
    fi
    
    # Check commit message if provided
    if [[ $# -gt 0 ]]; then
        if ! check_commit_message "$1"; then
            failed_checks+=("commit-message")
            exit_code=1
        fi
    fi
    
    # Log results to KoreChain
    if [[ $exit_code -eq 0 ]]; then
        log_to_korechain "pre_commit_validation" "success" "All validation checks passed"
        success "All Sentinel validation checks passed!"
    else
        local failed_list=$(IFS=','; echo "${failed_checks[*]}")
        log_to_korechain "pre_commit_validation" "failure" "Failed checks: $failed_list"
        error "Sentinel validation failed. Failed checks: $failed_list"
        error "Please fix the issues above before committing."
    fi
    
    exit $exit_code
}

# Execute main function with all arguments
main "$@"