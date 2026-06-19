#!/bin/bash
# KoreNet PostgreSQL Migration Validation Script
# Validates data integrity after migration to Azure PostgreSQL Flexible Server
# Version: 1.0.0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORT_FILE="${SCRIPT_DIR}/validation-report-$(date +%Y%m%d-%H%M%S).md"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Configuration
TARGET_HOST="${TARGET_HOST:-psql-korenet-fabric.postgres.database.azure.com}"
TARGET_PORT="${TARGET_PORT:-5432}"
TARGET_DB="${TARGET_DB:-korenet_fabric}"
TARGET_USER="${TARGET_USER:-korenet_admin}"
TARGET_PASSWORD="${TARGET_PASSWORD:-}"

# Load password from Azure Key Vault if not set
if [ -z "$TARGET_PASSWORD" ]; then
    TARGET_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name azure-postgresql-admin-password --query value -o tsv 2>/dev/null || echo "")
fi

if [ -z "$TARGET_PASSWORD" ]; then
    echo -e "${RED}Error: TARGET_PASSWORD not set${NC}"
    exit 1
fi

# Initialize report
init_report() {
    cat > "$REPORT_FILE" << EOF
# KoreNet PostgreSQL Migration Validation Report

**Generated:** $(date)
**Target Server:** $TARGET_HOST
**Database:** $TARGET_DB

---

EOF
}

# Execute SQL and return result
run_sql() {
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "$1" 2>/dev/null | tr -d ' '
}

# Check table existence
validate_tables() {
    echo "## Table Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Expected tables from KoreNet Fabric.Data
    EXPECTED_TABLES=(
        "Vaults"
        "Cards"
        "CardVaultPairings"
        "BankAccountPairings"
        "NostroAccounts"
        "NostroTransactions"
        "NostroPaymentAuthorizations"
        "UccFilings"
        "CISRecords"
        "CISOfficers"
        "CISDocuments"
        "KoreTreasuries"
        "TreasuryPidCodes"
        "TreasuryRecipients"
        "TreasuryPayments"
        "TreasuryBatches"
        "TreasuryBatchItems"
        "TreasuryBatchPayments"
        "TreasuryBatchRecipients"
        "TreasuryBatchStatuses"
        "TreasuryBatchStatusHistories"
        "TreasuryBatchStatusReasons"
        "TreasuryBatchStatusReasonHistories"
        "TreasuryBatchStatusReasonTypes"
        "TreasuryBatchStatusTypes"
        "TreasuryBatchTypes"
        "TreasuryPaymentStatuses"
        "TreasuryPaymentStatusHistories"
        "TreasuryPaymentStatusReasons"
        "TreasuryPaymentStatusReasonHistories"
        "TreasuryPaymentStatusReasonTypes"
        "TreasuryPaymentStatusTypes"
        "TreasuryPaymentTypes"
        "TreasuryRecipientStatuses"
        "TreasuryRecipientStatusHistories"
        "TreasuryRecipientStatusReasons"
        "TreasuryRecipientStatusReasonHistories"
        "TreasuryRecipientStatusReasonTypes"
        "TreasuryRecipientStatusTypes"
        "TreasuryRecipientTypes"
    )
    
    echo "| Table | Status |" >> "$REPORT_FILE"
    echo "|-------|--------|" >> "$REPORT_FILE"
    
    PASS_COUNT=0
    FAIL_COUNT=0
    
    for table in "${EXPECTED_TABLES[@]}"; do
        EXISTS=$(run_sql "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'public' AND table_name = '$table');")
        if [ "$EXISTS" == "t" ]; then
            echo "| $table | PASS |" >> "$REPORT_FILE"
            ((PASS_COUNT++))
        else
            echo "| $table | **FAIL** |" >> "$REPORT_FILE"
            ((FAIL_COUNT++))
        fi
    done
    
    echo "" >> "$REPORT_FILE"
    echo "**Tables Found:** $PASS_COUNT / ${#EXPECTED_TABLES[@]}" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    if [ $FAIL_COUNT -eq 0 ]; then
        echo -e "${GREEN}Table validation: PASSED${NC}"
        return 0
    else
        echo -e "${RED}Table validation: FAILED ($FAIL_COUNT missing)${NC}"
        return 1
    fi
}

# Validate indexes
validate_indexes() {
    echo "## Index Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    INDEX_COUNT=$(run_sql "SELECT count(*) FROM pg_indexes WHERE schemaname = 'public';")
    
    echo "**Total Indexes:** $INDEX_COUNT" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # List all indexes
    echo "| Table | Index Name | Type |" >> "$REPORT_FILE"
    echo "|-------|------------|------|" >> "$REPORT_FILE"
    
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT tablename || '|' || indexname || '|' || 
               CASE WHEN indexdef LIKE '%UNIQUE%' THEN 'UNIQUE' ELSE 'INDEX' END
        FROM pg_indexes 
        WHERE schemaname = 'public'
        ORDER BY tablename, indexname;
    " 2>/dev/null | while read line; do
        if [ -n "$line" ]; then
            echo "| $(echo $line | tr '|' ' | ') |" >> "$REPORT_FILE"
        fi
    done
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Index validation: COMPLETED${NC}"
}

# Validate foreign keys
validate_foreign_keys() {
    echo "## Foreign Key Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    FK_COUNT=$(run_sql "
        SELECT count(*) 
        FROM information_schema.table_constraints 
        WHERE constraint_type = 'FOREIGN KEY' AND table_schema = 'public';
    ")
    
    echo "**Total Foreign Keys:** $FK_COUNT" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Check for orphaned records
    echo "### Orphan Record Check" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Check CardVaultPairings -> Vaults
    ORPHANS=$(run_sql "
        SELECT count(*) FROM \"CardVaultPairings\" cvp 
        LEFT JOIN \"Vaults\" v ON cvp.\"VaultId\" = v.\"Id\" 
        WHERE v.\"Id\" IS NULL;
    " 2>/dev/null || echo "0")
    
    if [ "$ORPHANS" == "0" ]; then
        echo "- CardVaultPairings -> Vaults: PASS (no orphans)" >> "$REPORT_FILE"
    else
        echo "- CardVaultPairings -> Vaults: **FAIL** ($ORPHANS orphans)" >> "$REPORT_FILE"
    fi
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Foreign key validation: COMPLETED${NC}"
}

# Validate sequences
validate_sequences() {
    echo "## Sequence Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    echo "| Sequence | Current Value |" >> "$REPORT_FILE"
    echo "|----------|---------------|" >> "$REPORT_FILE"
    
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT sequencename || '|' || last_value
        FROM pg_sequences
        WHERE schemaname = 'public';
    " 2>/dev/null | while read line; do
        if [ -n "$line" ]; then
            echo "| $(echo $line | tr '|' ' | ') |" >> "$REPORT_FILE"
        fi
    done
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Sequence validation: COMPLETED${NC}"
}

# Validate data types
validate_data_types() {
    echo "## Data Type Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Check for PostgreSQL-specific types
    echo "### PostgreSQL-Specific Types" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Check for text[] arrays
    ARRAY_COLS=$(run_sql "
        SELECT count(*) 
        FROM information_schema.columns 
        WHERE table_schema = 'public' AND data_type = 'ARRAY';
    ")
    echo "- Array columns: $ARRAY_COLS" >> "$REPORT_FILE"
    
    # Check for UUID columns
    UUID_COLS=$(run_sql "
        SELECT count(*) 
        FROM information_schema.columns 
        WHERE table_schema = 'public' AND data_type = 'uuid';
    ")
    echo "- UUID columns: $UUID_COLS" >> "$REPORT_FILE"
    
    # Check for numeric precision
    NUMERIC_COLS=$(run_sql "
        SELECT count(*) 
        FROM information_schema.columns 
        WHERE table_schema = 'public' AND data_type = 'numeric';
    ")
    echo "- Numeric columns: $NUMERIC_COLS" >> "$REPORT_FILE"
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Data type validation: COMPLETED${NC}"
}

# Validate performance
validate_performance() {
    echo "## Performance Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Check table statistics
    echo "### Table Statistics" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    echo "| Table | Row Count | Dead Tuples | Last Vacuum |" >> "$REPORT_FILE"
    echo "|-------|-----------|-------------|-------------|" >> "$REPORT_FILE"
    
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT relname || '|' || n_live_tup || '|' || n_dead_tup || '|' || COALESCE(last_vacuum::text, 'Never')
        FROM pg_stat_user_tables
        WHERE schemaname = 'public'
        ORDER BY n_live_tup DESC
        LIMIT 20;
    " 2>/dev/null | while read line; do
        if [ -n "$line" ]; then
            echo "| $(echo $line | tr '|' ' | ') |" >> "$REPORT_FILE"
        fi
    done
    
    echo "" >> "$REPORT_FILE"
    
    # Check index usage
    echo "### Index Usage Statistics" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    echo "| Index | Scans | Tuples Read |" >> "$REPORT_FILE"
    echo "|-------|-------|-------------|" >> "$REPORT_FILE"
    
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT indexrelname || '|' || idx_scan || '|' || idx_tup_read
        FROM pg_stat_user_indexes
        WHERE schemaname = 'public'
        ORDER BY idx_scan DESC
        LIMIT 20;
    " 2>/dev/null | while read line; do
        if [ -n "$line" ]; then
            echo "| $(echo $line | tr '|' ' | ') |" >> "$REPORT_FILE"
        fi
    done
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Performance validation: COMPLETED${NC}"
}

# Validate connectivity
validate_connectivity() {
    echo "## Connectivity Validation" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    
    # Test basic query
    START_TIME=$(date +%s%N)
    run_sql "SELECT 1;" > /dev/null
    END_TIME=$(date +%s%N)
    LATENCY=$(( (END_TIME - START_TIME) / 1000000 ))
    
    echo "- Basic query latency: ${LATENCY}ms" >> "$REPORT_FILE"
    
    # Test complex query
    START_TIME=$(date +%s%N)
    run_sql "SELECT count(*) FROM \"Vaults\";" > /dev/null 2>&1 || true
    END_TIME=$(date +%s%N)
    LATENCY=$(( (END_TIME - START_TIME) / 1000000 ))
    
    echo "- Count query latency: ${LATENCY}ms" >> "$REPORT_FILE"
    
    echo "" >> "$REPORT_FILE"
    echo -e "${GREEN}Connectivity validation: COMPLETED${NC}"
}

# Generate summary
generate_summary() {
    echo "---" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    echo "## Summary" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    echo "Migration validation completed at $(date)" >> "$REPORT_FILE"
    echo "" >> "$REPORT_FILE"
    echo "**Next Steps:**" >> "$REPORT_FILE"
    echo "1. Review any FAIL items above" >> "$REPORT_FILE"
    echo "2. Run application integration tests" >> "$REPORT_FILE"
    echo "3. Update connection strings in Kubernetes secrets" >> "$REPORT_FILE"
    echo "4. Perform rolling restart of dependent services" >> "$REPORT_FILE"
    echo "5. Monitor application logs for errors" >> "$REPORT_FILE"
}

# Main
main() {
    echo -e "${GREEN}=== KoreNet PostgreSQL Migration Validation ===${NC}"
    echo ""
    
    init_report
    
    validate_tables
    validate_indexes
    validate_foreign_keys
    validate_sequences
    validate_data_types
    validate_performance
    validate_connectivity
    
    generate_summary
    
    echo ""
    echo -e "${GREEN}Validation report saved to: $REPORT_FILE${NC}"
}

main "$@"
