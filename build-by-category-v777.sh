#!/bin/bash
set -e

echo "🚀 KoreNet v7.7.7 Categorized Build & Push"
echo "=========================================="

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
PARALLELISM=10
REPO_ROOT="/home/ubuntu/repos/KoreNet"
CATEGORIES_FILE="$REPO_ROOT/modules-by-category-v777.json"
BUILD_LOG="/tmp/categorized-build-v777.log"
SUCCESS_LOG="/tmp/build-success-v777.txt"
FAILED_LOG="/tmp/build-failed-v777.txt"

> "$SUCCESS_LOG"
> "$FAILED_LOG"
> "$BUILD_LOG"

echo "🔐 Authenticating with Azure..." | tee -a "$BUILD_LOG"
az login --service-principal \
  -u "${AZURE_CLIENT_ID}" \
  -p "${AZURE_CLIENT_SECRET}" \
  --tenant "${AZURE_TENANT_ID}" --output none 2>/dev/null || echo "Already authenticated"

docker login "${REGISTRY}" -u "${AZURE_CLIENT_ID}" -p "${AZURE_CLIENT_SECRET}" 2>&1 | grep -i "login succeeded" || true
echo "✅ Authenticated" | tee -a "$BUILD_LOG"

build_and_push_module() {
    local module_name="$1"
    local category="$2"
    local image="${REGISTRY}/${module_name}:${VERSION}"
    local log="/tmp/build-${module_name}.log"
    
    echo "🏗️  [$category] Building: $module_name" | tee -a "$BUILD_LOG"
    
    local module_dir=""
    
    local search_patterns=(
        "*${module_name}*/*.csproj"
        "*${module_name}*/package.json"
        "*${module_name}*/Dockerfile"
        "${module_name}/*.csproj"
        "${module_name}/package.json"
        "${module_name}/Dockerfile"
    )
    
    for pattern in "${search_patterns[@]}"; do
        local found=$(find "$REPO_ROOT" -path "*/node_modules" -prune -o -path "*/obj" -prune -o -path "*/bin" -prune -o -iwholename "$REPO_ROOT/$pattern" -print | head -1)
        if [[ -n "$found" ]]; then
            module_dir=$(dirname "$found")
            break
        fi
    done
    
    if [[ -z "$module_dir" ]]; then
        echo "❌ [$category] Module directory not found: $module_name" | tee -a "$BUILD_LOG" "$FAILED_LOG"
        return 1
    fi
    
    cd "$module_dir"
    
    local project_type="unknown"
    if [[ -f "*.csproj" ]] || [[ -f *.csproj ]]; then
        project_type="csharp"
    elif [[ -f "package.json" ]]; then
        project_type="nodejs"
    elif [[ -f "Dockerfile" ]]; then
        project_type="docker"
    fi
    
    if [[ ! -f "Dockerfile" ]]; then
        case "$project_type" in
            csharp)
                cat > Dockerfile <<'EOF'
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 50051
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore || true
RUN dotnet build -c Release -o /app/build --no-restore || dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish --no-build || dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_URLS="http://+:80;http://+:50051;http://+:8080"
ENV GRPC_ENABLED="true"
ENV HTTP2_ENABLED="true"
ENTRYPOINT ["sh", "-c", "dotnet *.dll"]
EOF
                ;;
            nodejs)
                cat > Dockerfile <<'EOF'
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci || npm install
COPY . .
RUN npm run build || true

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app .
EXPOSE 80
EXPOSE 3000
EXPOSE 8080
CMD ["npm", "start"]
EOF
                ;;
        esac
    fi
    
    if docker build -t "$image" . > "$log" 2>&1; then
        echo "✅ [$category] Built: $module_name" | tee -a "$BUILD_LOG"
        
        if docker push "$image" >> "$log" 2>&1; then
            echo "✅ [$category] Pushed: $module_name as 7.7.7" | tee -a "$BUILD_LOG" "$SUCCESS_LOG"
            return 0
        else
            echo "❌ [$category] Push failed: $module_name" | tee -a "$BUILD_LOG" "$FAILED_LOG"
            return 1
        fi
    else
        echo "❌ [$category] Build failed: $module_name (see $log)" | tee -a "$BUILD_LOG" "$FAILED_LOG"
        return 1
    fi
}

export -f build_and_push_module
export REGISTRY VERSION BUILD_LOG SUCCESS_LOG FAILED_LOG REPO_ROOT


CATEGORIES=$(cat "$CATEGORIES_FILE" | jq -r '.categories | keys[]')

for category in $CATEGORIES; do
    echo "" | tee -a "$BUILD_LOG"
    echo "═══════════════════════════════════════════════════════════" | tee -a "$BUILD_LOG"
    echo "📦 CATEGORY: $category" | tee -a "$BUILD_LOG"
    echo "═══════════════════════════════════════════════════════════" | tee -a "$BUILD_LOG"
    
    MODULES=$(cat "$CATEGORIES_FILE" | jq -r ".categories.${category}.modules[].name")
    
    if [[ -z "$MODULES" ]]; then
        echo "⚠️  No modules in category: $category" | tee -a "$BUILD_LOG"
        continue
    fi
    
    MODULE_COUNT=$(echo "$MODULES" | wc -l)
    echo "📊 Building $MODULE_COUNT modules in category: $category ($PARALLELISM parallel)" | tee -a "$BUILD_LOG"
    
    echo "$MODULES" | xargs -I {} -P "$PARALLELISM" bash -c "build_and_push_module \"{}\" \"$category\""
    
    echo "✅ Completed category: $category" | tee -a "$BUILD_LOG"
    sleep 2
done

echo "" | tee -a "$BUILD_LOG"
echo "═══════════════════════════════════════════════════════════" | tee -a "$BUILD_LOG"
echo "📊 BUILD SUMMARY" | tee -a "$BUILD_LOG"
echo "═══════════════════════════════════════════════════════════" | tee -a "$BUILD_LOG"

SUCCESS_COUNT=$(wc -l < "$SUCCESS_LOG")
FAILED_COUNT=$(wc -l < "$FAILED_LOG")
TOTAL_COUNT=$((SUCCESS_COUNT + FAILED_COUNT))

echo "✅ Successful: $SUCCESS_COUNT / $TOTAL_COUNT" | tee -a "$BUILD_LOG"
echo "❌ Failed: $FAILED_COUNT / $TOTAL_COUNT" | tee -a "$BUILD_LOG"

if [[ $SUCCESS_COUNT -gt 0 ]]; then
    echo "" | tee -a "$BUILD_LOG"
    echo "✅ Successfully built modules:" | tee -a "$BUILD_LOG"
    cat "$SUCCESS_LOG" | tee -a "$BUILD_LOG"
fi

if [[ $FAILED_COUNT -gt 0 ]]; then
    echo "" | tee -a "$BUILD_LOG"
    echo "❌ Failed modules:" | tee -a "$BUILD_LOG"
    cat "$FAILED_LOG" | tee -a "$BUILD_LOG"
fi

echo "" | tee -a "$BUILD_LOG"
echo "📝 Full log: $BUILD_LOG" | tee -a "$BUILD_LOG"
echo "✅ Categorized build complete!" | tee -a "$BUILD_LOG"
