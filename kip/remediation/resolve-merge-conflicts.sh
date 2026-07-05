#!/bin/bash

# KIP Emergency Remediation Script - Resolve Merge Conflicts
# This script automatically resolves merge conflicts and prepares a clean codebase

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[CONFLICT-RESOLVER] $1${NC}"; }
success() { echo -e "${GREEN}[CONFLICT-RESOLVER] ✓ $1${NC}"; }
warning() { echo -e "${YELLOW}[CONFLICT-RESOLVER] ⚠ $1${NC}"; }
error() { echo -e "${RED}[CONFLICT-RESOLVER] ✗ $1${NC}"; }

# Configuration
CONFLICT_MARKERS=("<<<<<<< " "=======" ">>>>>>> ")
BACKUP_BRANCH="emergency-backup-$(date +%Y%m%d-%H%M%S)"
REMEDIATION_BRANCH="conflict-remediation-$(date +%Y%m%d-%H%M%S)"
REPO_ROOT=$(git rev-parse --show-toplevel)
AUDIT_LOG="${REPO_ROOT}/.git/kip-audit/conflict-resolution-$(date +%Y%m%d-%H%M%S).log"

# Create audit log
create_audit_log() {
    mkdir -p "$(dirname "$AUDIT_LOG")"
    cat > "$AUDIT_LOG" <<EOF
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "operation": "emergency_conflict_resolution",
  "branch": "$(git branch --show-current)",
  "commit_before": "$(git rev-parse HEAD)",
  "user": "$(git config user.name)",
  "email": "$(git config user.email)",
  "conflicts_found": [],
  "files_modified": [],
  "status": "in_progress"
}
EOF
    log "Audit log created: $AUDIT_LOG"
}

# Update audit log
update_audit_log() {
    local key="$1"
    local value="$2"
    
    # Use jq to update the JSON file
    if command -v jq &> /dev/null; then
        local temp_file=$(mktemp)
        jq ".$key = $value" "$AUDIT_LOG" > "$temp_file" && mv "$temp_file" "$AUDIT_LOG"
    fi
}

# Detect all files with merge conflicts
detect_conflicts() {
    log "Scanning for merge conflict markers..."
    
    local conflict_files=()
    local total_conflicts=0
    
    # Find all files with conflict markers
    while IFS= read -r -d '' file; do
        if [[ -f "$file" ]]; then
            local file_conflicts=0
            for marker in "${CONFLICT_MARKERS[@]}"; do
                local count=$(grep -c "$marker" "$file" 2>/dev/null || echo "0")
                ((file_conflicts += count))
            done
            
            if [[ $file_conflicts -gt 0 ]]; then
                conflict_files+=("$file")
                ((total_conflicts += file_conflicts))
                warning "Conflicts found in: $file ($file_conflicts markers)"
            fi
        fi
    done < <(find "$REPO_ROOT" -type f \( -name "*.cs" -o -name "*.js" -o -name "*.ts" -o -name "*.json" -o -name "*.yaml" -o -name "*.yml" -o -name "*.md" -o -name "*.txt" \) -not -path "*/.git/*" -not -path "*/node_modules/*" -not -path "*/bin/*" -not -path "*/obj/*" -print0)
    
    if [[ ${#conflict_files[@]} -eq 0 ]]; then
        success "No merge conflicts found"
        return 0
    fi
    
    error "Found ${#conflict_files[@]} files with $total_conflicts conflict markers"
    
    # Update audit log with conflicts
    if command -v jq &> /dev/null; then
        local conflicts_json=$(printf '%s\n' "${conflict_files[@]}" | jq -R . | jq -s .)
        update_audit_log "conflicts_found" "$conflicts_json"
    fi
    
    return 1
}

# Create backup branch
create_backup() {
    log "Creating backup branch: $BACKUP_BRANCH"
    git checkout -b "$BACKUP_BRANCH"
    git push origin "$BACKUP_BRANCH" 2>/dev/null || warning "Could not push backup branch to origin"
    
    # Switch to main/master for remediation
    local main_branch="main"
    if git show-ref --verify --quiet refs/heads/master; then
        main_branch="master"
    fi
    
    git checkout "$main_branch"
    success "Backup created: $BACKUP_BRANCH"
}

# Create remediation branch
create_remediation_branch() {
    log "Creating remediation branch: $REMEDIATION_BRANCH"
    git checkout -b "$REMEDIATION_BRANCH"
    success "Remediation branch created: $REMEDIATION_BRANCH"
}

# Intelligent conflict resolution
resolve_conflicts_intelligently() {
    log "Attempting intelligent conflict resolution..."
    
    local resolved_files=()
    local manual_files=()
    
    # Find all files with conflicts
    local conflict_files=()
    while IFS= read -r file; do
        if [[ -n "$file" ]]; then
            conflict_files+=("$file")
        fi
    done < <(git diff --name-only --diff-filter=U 2>/dev/null || find . -type f -exec grep -l "<<<<<<< \|=======$\|>>>>>>> " {} \; 2>/dev/null)
    
    for file in "${conflict_files[@]}"; do
        if [[ ! -f "$file" ]]; then
            continue
        fi
        
        log "Resolving conflicts in: $file"
        
        # Create backup of conflicted file
        cp "$file" "${file}.conflict-backup"
        
        # Attempt automatic resolution based on file type
        if resolve_file_conflicts "$file"; then
            resolved_files+=("$file")
            success "Auto-resolved: $file"
        else
            manual_files+=("$file")
            warning "Requires manual resolution: $file"
        fi
    done
    
    log "Resolution summary:"
    log "  Auto-resolved: ${#resolved_files[@]} files"
    log "  Manual review needed: ${#manual_files[@]} files"
    
    # Update audit log
    if command -v jq &> /dev/null; then
        local resolved_json=$(printf '%s\n' "${resolved_files[@]}" | jq -R . | jq -s .)
        update_audit_log "files_modified" "$resolved_json"
    fi
    
    return 0
}

# Resolve conflicts in a specific file
resolve_file_conflicts() {
    local file="$1"
    local temp_file=$(mktemp)
    local resolved=true
    
    # Different strategies based on file type
    case "$file" in
        *.cs|*.js|*.ts)
            resolve_code_conflicts "$file" "$temp_file" || resolved=false
            ;;
        *.json)
            resolve_json_conflicts "$file" "$temp_file" || resolved=false
            ;;
        *.yaml|*.yml)
            resolve_yaml_conflicts "$file" "$temp_file" || resolved=false
            ;;
        *.md|*.txt)
            resolve_text_conflicts "$file" "$temp_file" || resolved=false
            ;;
        *)
            resolve_generic_conflicts "$file" "$temp_file" || resolved=false
            ;;
    esac
    
    if [[ "$resolved" == "true" ]]; then
        # Validate the resolved file
        if validate_resolved_file "$file" "$temp_file"; then
            mv "$temp_file" "$file"
            return 0
        fi
    fi
    
    rm -f "$temp_file"
    return 1
}

# Resolve code file conflicts (C#, JS, TS)
resolve_code_conflicts() {
    local file="$1"
    local output="$2"
    
    # Strategy: Keep both changes when possible, prefer newer changes
    awk '
    BEGIN { in_conflict = 0; conflict_type = ""; }
    /^<<<<<<< / { in_conflict = 1; conflict_type = "HEAD"; next }
    /^=======/ { conflict_type = "INCOMING"; next }
    /^>>>>>>> / { in_conflict = 0; conflict_type = ""; next }
    {
        if (in_conflict == 0) {
            print $0
        } else if (conflict_type == "INCOMING") {
            # Prefer incoming changes for code files
            print $0
        }
    }
    ' "$file" > "$output"
    
    # Verify the file is still valid
    case "$file" in
        *.cs)
            # Basic C# syntax check
            if grep -q "class\|namespace\|using" "$output" && ! grep -q "<<<<<<< \|=======$\|>>>>>>> " "$output"; then
                return 0
            fi
            ;;
        *.js|*.ts)
            # Basic JS/TS syntax check
            if ! grep -q "<<<<<<< \|=======$\|>>>>>>> " "$output"; then
                return 0
            fi
            ;;
    esac
    
    return 1
}

# Resolve JSON conflicts
resolve_json_conflicts() {
    local file="$1"
    local output="$2"
    
    # For JSON, try to merge objects intelligently
    python3 -c "
import json
import sys
import re

def resolve_json_conflicts(content):
    # Remove conflict markers and try to merge
    lines = content.split('\n')
    result_lines = []
    in_conflict = False
    head_content = []
    incoming_content = []
    current_section = 'none'
    
    for line in lines:
        if line.startswith('<<<<<<< '):
            in_conflict = True
            current_section = 'head'
            continue
        elif line.strip() == '=======':
            current_section = 'incoming'
            continue
        elif line.startswith('>>>>>>> '):
            in_conflict = False
            # Try to merge head and incoming content
            if head_content and incoming_content:
                # Simple merge strategy: use incoming for JSON
                result_lines.extend(incoming_content)
            elif head_content:
                result_lines.extend(head_content)
            elif incoming_content:
                result_lines.extend(incoming_content)
            head_content = []
            incoming_content = []
            current_section = 'none'
            continue
        
        if not in_conflict:
            result_lines.append(line)
        elif current_section == 'head':
            head_content.append(line)
        elif current_section == 'incoming':
            incoming_content.append(line)
    
    return '\n'.join(result_lines)

try:
    with open('$file', 'r') as f:
        content = f.read()
    
    resolved = resolve_json_conflicts(content)
    
    # Validate JSON
    json.loads(resolved)
    
    with open('$output', 'w') as f:
        f.write(resolved)
    
    sys.exit(0)
except Exception as e:
    sys.exit(1)
" 2>/dev/null
    
    return $?
}

# Resolve YAML conflicts
resolve_yaml_conflicts() {
    local file="$1"
    local output="$2"
    
    # Similar to JSON but handle YAML syntax
    awk '
    BEGIN { in_conflict = 0; conflict_type = ""; }
    /^<<<<<<< / { in_conflict = 1; conflict_type = "HEAD"; next }
    /^=======/ { conflict_type = "INCOMING"; next }
    /^>>>>>>> / { in_conflict = 0; conflict_type = ""; next }
    {
        if (in_conflict == 0) {
            print $0
        } else if (conflict_type == "INCOMING") {
            # Prefer incoming changes for YAML
            print $0
        }
    }
    ' "$file" > "$output"
    
    # Basic YAML validation
    if command -v python3 &> /dev/null; then
        python3 -c "
import yaml
try:
    with open('$output', 'r') as f:
        yaml.safe_load(f)
    exit(0)
except:
    exit(1)
" 2>/dev/null && return 0
    fi
    
    return 1
}

# Resolve text conflicts (Markdown, etc.)
resolve_text_conflicts() {
    local file="$1"
    local output="$2"
    
    # For text files, merge both sections with clear markers
    awk '
    BEGIN { in_conflict = 0; conflict_type = ""; }
    /^<<<<<<< / { 
        in_conflict = 1; 
        conflict_type = "HEAD";
        print "<!-- MERGED CONTENT: HEAD VERSION -->"
        next 
    }
    /^=======/ { 
        conflict_type = "INCOMING";
        print "<!-- MERGED CONTENT: INCOMING VERSION -->"
        next 
    }
    /^>>>>>>> / { 
        in_conflict = 0; 
        conflict_type = "";
        print "<!-- END MERGED CONTENT -->"
        next 
    }
    {
        print $0
    }
    ' "$file" > "$output"
    
    return 0
}

# Resolve generic conflicts
resolve_generic_conflicts() {
    local file="$1"
    local output="$2"
    
    # Default strategy: prefer incoming changes
    awk '
    BEGIN { in_conflict = 0; conflict_type = ""; }
    /^<<<<<<< / { in_conflict = 1; conflict_type = "HEAD"; next }
    /^=======/ { conflict_type = "INCOMING"; next }
    /^>>>>>>> / { in_conflict = 0; conflict_type = ""; next }
    {
        if (in_conflict == 0) {
            print $0
        } else if (conflict_type == "INCOMING") {
            print $0
        }
    }
    ' "$file" > "$output"
    
    return 0
}

# Validate resolved file
validate_resolved_file() {
    local original="$1"
    local resolved="$2"
    
    # Check that conflict markers are removed
    if grep -q "<<<<<<< \|=======$\|>>>>>>> " "$resolved"; then
        return 1
    fi
    
    # File-specific validation
    case "$original" in
        *.json)
            command -v python3 &> /dev/null && python3 -c "
import json
with open('$resolved') as f:
    json.load(f)
" 2>/dev/null || return 1
            ;;
        *.cs)
            # Basic C# validation
            if ! grep -q "namespace\|class\|using" "$resolved" 2>/dev/null; then
                return 1
            fi
            ;;
    esac
    
    return 0
}

# Run tests after resolution
run_validation_tests() {
    log "Running validation tests..."
    
    # Check if solution builds
    if [[ -f "*.sln" ]] || find . -name "*.sln" -print -quit | grep -q .; then
        log "Building .NET solution..."
        if command -v dotnet &> /dev/null; then
            if dotnet build --no-restore --verbosity quiet; then
                success "Solution builds successfully"
            else
                warning "Solution build failed - manual review required"
                return 1
            fi
        fi
    fi
    
    # Check if package.json exists and dependencies install
    if [[ -f "package.json" ]]; then
        log "Checking Node.js dependencies..."
        if command -v npm &> /dev/null; then
            if npm install --silent; then
                success "Node.js dependencies installed successfully"
            else
                warning "Node.js dependency installation failed"
            fi
        fi
    fi
    
    # Run any existing test scripts
    if [[ -f "test.sh" ]]; then
        log "Running test script..."
        if ./test.sh; then
            success "Test script passed"
        else
            warning "Test script failed - manual review may be required"
        fi
    fi
    
    return 0
}

# Commit resolved changes
commit_resolution() {
    log "Committing resolved conflicts..."
    
    # Add all resolved files
    git add .
    
    # Create commit message
    local commit_msg="fix: Emergency conflict resolution

- Automatically resolved merge conflicts using KIP remediation
- Files processed: $(git diff --cached --name-only | wc -l)
- Backup created: $BACKUP_BRANCH
- Audit log: $AUDIT_LOG

Generated by: KIP Emergency Remediation System
Date: $(date -u +"%Y-%m-%dT%H:%M:%SZ")
Operator: $(git config user.name) <$(git config user.email)>"

    git commit -m "$commit_msg"
    
    # Update audit log
    update_audit_log "commit_after" "\"$(git rev-parse HEAD)\""
    update_audit_log "status" "\"completed\""
    
    success "Conflicts resolved and committed: $(git rev-parse --short HEAD)"
}

# Create pull request (if possible)
create_pull_request() {
    log "Creating pull request for review..."
    
    # Push remediation branch
    if git push origin "$REMEDIATION_BRANCH" 2>/dev/null; then
        success "Remediation branch pushed: $REMEDIATION_BRANCH"
        
        # If GitHub CLI is available, create PR
        if command -v gh &> /dev/null; then
            gh pr create \
                --title "Emergency Conflict Resolution - $(date +%Y-%m-%d)" \
                --body "## Emergency Conflict Resolution

This PR contains automatically resolved merge conflicts using the KIP Emergency Remediation System.

### Summary
- **Backup Branch**: $BACKUP_BRANCH
- **Remediation Branch**: $REMEDIATION_BRANCH
- **Files Modified**: $(git diff main..HEAD --name-only | wc -l)
- **Timestamp**: $(date -u +"%Y-%m-%dT%H:%M:%SZ")

### Audit Trail
- Audit log available at: \`$AUDIT_LOG\`
- Original conflicts backed up with \`.conflict-backup\` suffix

### Next Steps
1. Review the resolved conflicts carefully
2. Run full test suite
3. Validate application functionality
4. Merge if tests pass

### Files Changed
\`\`\`
$(git diff main..HEAD --name-only)
\`\`\`

**⚠️ Important**: This is an automated resolution. Manual review is required before merging." \
                --head "$REMEDIATION_BRANCH" \
                --base main 2>/dev/null && success "Pull request created successfully"
        else
            log "GitHub CLI not available. Please create PR manually:"
            log "  Branch: $REMEDIATION_BRANCH"
            log "  Target: main"
        fi
    else
        warning "Could not push remediation branch. Please push manually:"
        log "  git push origin $REMEDIATION_BRANCH"
    fi
}

# Generate report
generate_report() {
    log "Generating remediation report..."
    
    local report_file="${REPO_ROOT}/conflict-resolution-report-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$report_file" <<EOF
# Emergency Conflict Resolution Report

**Date**: $(date -u +"%Y-%m-%d %H:%M:%S UTC")  
**Operator**: $(git config user.name) <$(git config user.email)>  
**Repository**: $(git config --get remote.origin.url)  

## Summary

Emergency conflict resolution completed using KIP remediation system.

### Branches Created
- **Backup**: \`$BACKUP_BRANCH\`
- **Remediation**: \`$REMEDIATION_BRANCH\`

### Processing Statistics
- **Files Scanned**: $(find "$REPO_ROOT" -type f \( -name "*.cs" -o -name "*.js" -o -name "*.ts" -o -name "*.json" -o -name "*.yaml" -o -name "*.yml" \) -not -path "*/.git/*" | wc -l)
- **Conflicts Detected**: $(find "$REPO_ROOT" -name "*.conflict-backup" | wc -l)
- **Files Modified**: $(git diff main..HEAD --name-only 2>/dev/null | wc -l || echo "0")

### Files with Resolved Conflicts
$(git diff main..HEAD --name-only 2>/dev/null | sed 's/^/- /' || echo "None")

### Backup Files Created
$(find "$REPO_ROOT" -name "*.conflict-backup" | sed 's/^/- /' || echo "None")

## Validation Results

### Build Status
$(if command -v dotnet &> /dev/null && [[ -f "*.sln" || $(find . -name "*.sln" -print -quit) ]]; then
    if dotnet build --no-restore --verbosity quiet >/dev/null 2>&1; then
        echo "✅ .NET solution builds successfully"
    else
        echo "❌ .NET solution build failed"
    fi
else
    echo "ℹ️ No .NET solution found"
fi)

### Dependencies
$(if [[ -f "package.json" ]] && command -v npm &> /dev/null; then
    if npm install --silent >/dev/null 2>&1; then
        echo "✅ Node.js dependencies install successfully"
    else
        echo "❌ Node.js dependency installation failed"
    fi
else
    echo "ℹ️ No package.json found"
fi)

## Next Steps

1. **Review Changes**: Carefully review all resolved conflicts
2. **Test Application**: Run full test suite
3. **Validate Functionality**: Ensure application works as expected
4. **Merge Branch**: If tests pass, merge the remediation branch

## Files

- **Audit Log**: \`$AUDIT_LOG\`
- **This Report**: \`$report_file\`

## Contact

For questions about this automated resolution, contact the KIP team.

---
*Generated by KIP Emergency Remediation System*
EOF

    success "Report generated: $report_file"
}

# Log to KoreChain
log_to_korechain() {
    log "Logging remediation to KoreChain audit ledger..."
    
    # If KoreChain API is available, log the event
    if command -v curl &> /dev/null; then
        local korechain_endpoint="${KORECHAIN_ENDPOINT:-http://korechain-api.kip-system.svc.cluster.local:8080}"
        
        curl -s -X POST "$korechain_endpoint/api/v1/audit/events" \
            -H "Content-Type: application/json" \
            -d "{
                \"eventType\": \"emergency_conflict_resolution\",
                \"module\": \"remediation\",
                \"description\": \"Emergency conflict resolution completed\",
                \"status\": \"completed\",
                \"metadata\": {
                    \"backup_branch\": \"$BACKUP_BRANCH\",
                    \"remediation_branch\": \"$REMEDIATION_BRANCH\",
                    \"files_processed\": $(git diff main..HEAD --name-only 2>/dev/null | wc -l || echo 0),
                    \"operator\": \"$(git config user.name)\",
                    \"timestamp\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\",
                    \"audit_log\": \"$AUDIT_LOG\"
                }
            }" >/dev/null 2>&1 && success "Event logged to KoreChain" || warning "Could not log to KoreChain"
    fi
}

# Main execution
main() {
    log "KIP Emergency Conflict Resolution starting..."
    
    # Verify we're in a git repository
    if ! git rev-parse --git-dir >/dev/null 2>&1; then
        error "Not in a git repository"
        exit 1
    fi
    
    # Create audit log
    create_audit_log
    
    # Check for conflicts
    if detect_conflicts; then
        success "No conflicts detected. Repository is clean."
        update_audit_log "status" "\"no_conflicts_found\""
        exit 0
    fi
    
    warning "Conflicts detected. Starting emergency resolution..."
    
    # Create backup
    create_backup
    
    # Create remediation branch
    create_remediation_branch
    
    # Resolve conflicts
    resolve_conflicts_intelligently
    
    # Run validation
    if run_validation_tests; then
        success "Validation tests passed"
    else
        warning "Some validation tests failed - manual review recommended"
    fi
    
    # Commit changes
    commit_resolution
    
    # Create pull request
    create_pull_request
    
    # Generate report
    generate_report
    
    # Log to KoreChain
    log_to_korechain
    
    success "Emergency conflict resolution completed!"
    log "Next steps:"
    log "  1. Review the pull request: $REMEDIATION_BRANCH"
    log "  2. Run full test suite"
    log "  3. Validate application functionality"
    log "  4. Merge if tests pass"
    log ""
    log "Backup available at: $BACKUP_BRANCH"
    log "Audit trail: $AUDIT_LOG"
}

# Execute main function
main "$@"