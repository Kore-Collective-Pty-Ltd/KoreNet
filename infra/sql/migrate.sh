#!/bin/bash
# KoreNet SQL Migration Runner
# Version: 7.7.7
# Purpose: Execute SQL migrations in order against Azure SQL database

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
WHITE='\033[1;37m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Default values
MIGRATION_PATH="$SCRIPT_DIR"
DRY_RUN=false
VERBOSE=false

# Usage
usage() {
    echo "Usage: $0 -c <connection_string> [-p <migration_path>] [-d] [-v]"
    echo ""
    echo "Options:"
    echo "  -c    Connection string (required)"
    echo "  -p    Migration path (default: script directory)"
    echo "  -d    Dry run - show what would be executed without making changes"
    echo "  -v    Verbose output"
    echo "  -h    Show this help message"
    exit 1
}

# Parse arguments
while getopts "c:p:dvh" opt; do
    case $opt in
        c) CONNECTION_STRING="$OPTARG" ;;
        p) MIGRATION_PATH="$OPTARG" ;;
        d) DRY_RUN=true ;;
        v) VERBOSE=true ;;
        h) usage ;;
        *) usage ;;
    esac
done

# Validate required arguments
if [ -z "$CONNECTION_STRING" ]; then
    echo -e "${RED}ERROR: Connection string is required${NC}"
    usage
fi

echo -e "${CYAN}============================================${NC}"
echo -e "${CYAN}KoreNet SQL Migration Runner v7.7.7${NC}"
echo -e "${CYAN}============================================${NC}"
echo ""

# Find SQL files
SQL_FILES=$(find "$MIGRATION_PATH" -maxdepth 1 -name "*.sql" -type f | sort)
FILE_COUNT=$(echo "$SQL_FILES" | grep -c . || echo 0)

if [ "$FILE_COUNT" -eq 0 ]; then
    echo -e "${YELLOW}No SQL files found in $MIGRATION_PATH${NC}"
    exit 0
fi

echo -e "${GREEN}Found $FILE_COUNT migration file(s):${NC}"
for file in $SQL_FILES; do
    echo -e "  - $(basename "$file")"
done
echo ""

if [ "$DRY_RUN" = true ]; then
    echo -e "${YELLOW}[DRY RUN] No changes will be made to the database.${NC}"
    echo ""
fi

# Create migration tracking table SQL
CREATE_TRACKING_TABLE="
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'migrations')
BEGIN
    EXEC('CREATE SCHEMA migrations');
END

IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'migration_history' AND schema_id = SCHEMA_ID('migrations'))
BEGIN
    CREATE TABLE migrations.migration_history (
        Id INT IDENTITY(1,1) PRIMARY KEY,
        MigrationName NVARCHAR(255) NOT NULL,
        AppliedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
        Checksum NVARCHAR(64) NOT NULL,
        ExecutionTimeMs INT NOT NULL,
        AppliedBy NVARCHAR(100) NOT NULL DEFAULT SYSTEM_USER,
        CONSTRAINT UQ_MigrationHistory_Name UNIQUE (MigrationName)
    );
END
"

# Function to calculate file checksum
get_checksum() {
    sha256sum "$1" | cut -d' ' -f1 | head -c 64
}

# Function to execute SQL using sqlcmd
execute_sql() {
    local sql="$1"
    local description="$2"
    
    # Parse connection string components
    local server=$(echo "$CONNECTION_STRING" | grep -oP 'Server=\K[^;]+' || echo "")
    local database=$(echo "$CONNECTION_STRING" | grep -oP 'Database=\K[^;]+' || echo "")
    local user=$(echo "$CONNECTION_STRING" | grep -oP 'User Id=\K[^;]+' || echo "")
    local password=$(echo "$CONNECTION_STRING" | grep -oP 'Password=\K[^;]+' || echo "")
    
    if command -v sqlcmd &> /dev/null; then
        echo "$sql" | sqlcmd -S "$server" -d "$database" -U "$user" -P "$password" -b -I
        return $?
    elif command -v mssql-cli &> /dev/null; then
        echo "$sql" | mssql-cli -S "$server" -d "$database" -U "$user" -P "$password"
        return $?
    else
        echo -e "${RED}ERROR: sqlcmd or mssql-cli not found. Please install SQL Server command line tools.${NC}"
        exit 1
    fi
}

# Function to execute SQL file
execute_sql_file() {
    local file="$1"
    local server=$(echo "$CONNECTION_STRING" | grep -oP 'Server=\K[^;]+' || echo "")
    local database=$(echo "$CONNECTION_STRING" | grep -oP 'Database=\K[^;]+' || echo "")
    local user=$(echo "$CONNECTION_STRING" | grep -oP 'User Id=\K[^;]+' || echo "")
    local password=$(echo "$CONNECTION_STRING" | grep -oP 'Password=\K[^;]+' || echo "")
    
    if command -v sqlcmd &> /dev/null; then
        sqlcmd -S "$server" -d "$database" -U "$user" -P "$password" -b -I -i "$file"
        return $?
    else
        echo -e "${RED}ERROR: sqlcmd not found. Please install SQL Server command line tools.${NC}"
        exit 1
    fi
}

# Function to check if migration was applied
is_migration_applied() {
    local migration_name="$1"
    local query="SELECT COUNT(*) FROM migrations.migration_history WHERE MigrationName = '$migration_name'"
    local result=$(execute_sql "$query" "Check migration" 2>/dev/null | grep -E '^[0-9]+$' | head -1)
    [ "$result" -gt 0 ] 2>/dev/null
}

# Function to get migration checksum from database
get_db_checksum() {
    local migration_name="$1"
    local query="SELECT Checksum FROM migrations.migration_history WHERE MigrationName = '$migration_name'"
    execute_sql "$query" "Get checksum" 2>/dev/null | grep -E '^[a-f0-9]{64}$' | head -1
}

# Function to record migration
record_migration() {
    local migration_name="$1"
    local checksum="$2"
    local execution_time="$3"
    local query="INSERT INTO migrations.migration_history (MigrationName, Checksum, ExecutionTimeMs) VALUES ('$migration_name', '$checksum', $execution_time)"
    execute_sql "$query" "Record migration"
}

# Main execution
echo -e "${CYAN}Creating migration tracking table...${NC}"
if [ "$DRY_RUN" = false ]; then
    execute_sql "$CREATE_TRACKING_TABLE" "Migration tracking table" || {
        echo -e "${RED}ERROR: Failed to create migration tracking table${NC}"
        exit 1
    }
fi
echo -e "${GREEN}Migration tracking table ready.${NC}"
echo ""

MIGRATIONS_APPLIED=0
MIGRATIONS_SKIPPED=0

for file in $SQL_FILES; do
    migration_name=$(basename "$file")
    checksum=$(get_checksum "$file")
    
    echo -e "${WHITE}Processing: $migration_name${NC}"
    
    if [ "$DRY_RUN" = false ]; then
        # Check if already applied
        if is_migration_applied "$migration_name"; then
            db_checksum=$(get_db_checksum "$migration_name")
            if [ "$db_checksum" = "$checksum" ]; then
                echo -e "  ${YELLOW}SKIPPED: Already applied${NC}"
                ((MIGRATIONS_SKIPPED++))
                continue
            else
                echo -e "  ${RED}ERROR: Checksum mismatch! Migration file has been modified after application.${NC}"
                echo -e "    ${RED}Expected: $db_checksum${NC}"
                echo -e "    ${RED}Actual:   $checksum${NC}"
                exit 1
            fi
        fi
    fi
    
    if [ "$DRY_RUN" = true ]; then
        echo -e "  ${YELLOW}[DRY RUN] Would execute migration${NC}"
        if [ "$VERBOSE" = true ]; then
            echo -e "  Checksum: $checksum"
        fi
        ((MIGRATIONS_APPLIED++))
        continue
    fi
    
    echo -e "  ${CYAN}Executing...${NC}"
    start_time=$(date +%s%3N)
    
    if execute_sql_file "$file"; then
        end_time=$(date +%s%3N)
        execution_time=$((end_time - start_time))
        
        # Record the migration
        record_migration "$migration_name" "$checksum" "$execution_time"
        echo -e "  ${GREEN}SUCCESS: Applied in ${execution_time}ms${NC}"
        ((MIGRATIONS_APPLIED++))
    else
        echo -e "  ${RED}ERROR: Migration failed${NC}"
        exit 1
    fi
done

echo ""
echo -e "${CYAN}============================================${NC}"
echo -e "${CYAN}Migration Summary${NC}"
echo -e "${CYAN}============================================${NC}"
echo -e "  ${GREEN}Applied: $MIGRATIONS_APPLIED${NC}"
echo -e "  ${YELLOW}Skipped: $MIGRATIONS_SKIPPED${NC}"
echo ""

if [ "$DRY_RUN" = true ]; then
    echo -e "${YELLOW}[DRY RUN] No changes were made to the database.${NC}"
else
    echo -e "${GREEN}All migrations completed successfully!${NC}"
fi
