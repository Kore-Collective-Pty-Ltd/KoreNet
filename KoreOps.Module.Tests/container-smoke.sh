#!/usr/bin/env bash
set -euo pipefail

if [[ "$(id -u)" == 0 ]]; then
    echo 'FAIL: container must run as non-root'
    exit 1
fi

check_rejected_configuration() {
    local connection="$1"
    local expected="$2"
    local output
    if output=$(KORENET_SQL_CONNECTION_STRING="$connection" dotnet /app/KoreOps.Module.dll 2>&1); then
        echo 'FAIL: invalid database configuration was accepted'
        exit 1
    fi
    if [[ "$output" != *"$expected"* ]]; then
        echo 'FAIL: database configuration rejection did not match expected policy'
        exit 1
    fi
}

check_rejected_configuration '' 'requires a managed Azure SQL connection string'
check_rejected_configuration 'Server=localhost;Initial Catalog=offline_test' 'requires a managed Azure SQL Database endpoint'
check_rejected_configuration 'Host=legacy-npg.example.invalid;Database=offline_test' 'requires a managed Azure SQL Database endpoint'

export Encryption__Key="$(head -c 32 /dev/urandom | base64)"
export KORENET_SQL_CONNECTION_STRING='Server=offline-test.database.windows.net;Initial Catalog=offline_test'
export ASPNETCORE_URLS='http://127.0.0.1:8080'
coproc HOST { dotnet /app/KoreOps.Module.dll 2>&1; }
host_pid=$HOST_PID
trap 'kill "$host_pid" 2>/dev/null || true' EXIT
listening=false
while IFS= read -r line <& "${HOST[0]}"; do
    if [[ "$line" == *'Now listening on:'* ]]; then
        listening=true
        break
    fi
done
if [[ "$listening" != true ]]; then
    echo 'FAIL: application exited before listening'
    exit 1
fi

check_http() {
    local path="$1"
    local expected="$2"
    local authorization="${3:-}"
    local status
    exec 3<>/dev/tcp/127.0.0.1/8080
    printf 'GET %s HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n' "$path" >&3
    if [[ -n "$authorization" ]]; then
        printf 'Authorization: Bearer %s\r\n' "$authorization" >&3
    fi
    printf '\r\n' >&3
    IFS= read -r status <&3
    exec 3<&-
    exec 3>&-
    if [[ "$status" != "HTTP/1.1 $expected "* ]]; then
        printf 'FAIL: %s expected %s\n' "$path" "$expected"
        exit 1
    fi
    printf 'PASS: %s returned %s\n' "$path" "$expected"
}

check_http /health/live 200
check_http /health/ready 503
check_http '/api/v1/koreops/uetr/search-by-kore-id?koreId=TEST%2FREFERENCE' 401
check_http '/api/v1/koreops/uetr/search-by-kore-id?koreId=TEST%2FREFERENCE' 401 malformed
echo 'PASS: non-root, missing/non-Azure-SQL configuration rejected, health and authentication verified'
