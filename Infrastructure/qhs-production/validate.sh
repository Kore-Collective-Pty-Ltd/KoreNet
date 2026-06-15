#!/bin/bash

set -e

echo "=== QHS Production Manifests Validation ==="
echo "Date: $(date)"
echo ""

VALIDATION_ERRORS=0

command_exists() {
    command -v "$1" >/dev/null 2>&1
}

echo "=== Validating YAML Manifests ==="
for file in *.yaml *.yml; do
    if [ -f "$file" ]; then
        echo -n "Checking $file: "
        if [[ "$file" == *"github-actions"* ]] || [[ "$file" == *"cicd"* ]]; then
            if head -10 "$file" | grep -q "name:\|on:\|jobs:"; then
                echo "✅ VALID (GitHub Actions workflow)"
            else
                echo "❌ INVALID (Invalid GitHub Actions syntax)"
                VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
            fi
        elif [[ "$file" == *"helm-values"* ]] || [[ "$file" == *"values"* ]]; then
            if [ -s "$file" ]; then
                echo "✅ VALID (Helm values file)"
            else
                echo "❌ INVALID (Empty Helm values file)"
                VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
            fi
        elif [[ "$file" == *"alerts"* ]] || [[ "$file" == *"prometheus"* ]]; then
            if head -10 "$file" | grep -q "groups:\|rules:"; then
                echo "✅ VALID (Prometheus alerts)"
            else
                echo "❌ INVALID (Invalid Prometheus alerts syntax)"
                VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
            fi
        else
            if head -10 "$file" | grep -q "apiVersion:" && head -10 "$file" | grep -q "kind:" && head -10 "$file" | grep -q "metadata:"; then
                echo "✅ VALID (Kubernetes manifest)"
            else
                echo "❌ INVALID (Missing required Kubernetes fields)"
                VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
            fi
        fi
    fi
done

echo -e "\n=== Validating JSON Files ==="
for file in *.json; do
    if [ -f "$file" ]; then
        echo -n "Checking $file: "
        if [ -s "$file" ] && head -1 "$file" | grep -q "^{" && tail -1 "$file" | grep -q "}$"; then
            echo "✅ VALID (Basic structure check)"
        else
            echo "❌ INVALID (Invalid JSON structure)"
            VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
        fi
    fi
done

echo -e "\n=== Validating Terraform Files ==="
for file in *.tf; do
    if [ -f "$file" ]; then
        echo -n "Checking $file: "
        if grep -q "resource\|variable\|output" "$file"; then
            echo "✅ VALID (Basic structure check)"
        else
            echo "❌ INVALID (Missing Terraform constructs)"
            VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
        fi
    fi
done

echo -e "\n=== Validating Shell Scripts ==="
for file in *.sh; do
    if [ -f "$file" ]; then
        echo -n "Checking $file: "
        if [ -x "$file" ] || chmod +x "$file" 2>/dev/null; then
            if head -1 "$file" | grep -q "^#!/bin/bash\|^#!/bin/sh"; then
                echo "✅ VALID (Executable with shebang)"
            else
                echo "⚠️  WARNING (Missing shebang)"
            fi
        else
            echo "❌ INVALID (Not executable)"
            VALIDATION_ERRORS=$((VALIDATION_ERRORS + 1))
        fi
    fi
done

echo -e "\n=== File Summary ==="
YAML_COUNT=$(ls -1 *.yaml *.yml 2>/dev/null | wc -l)
JSON_COUNT=$(ls -1 *.json 2>/dev/null | wc -l)
TF_COUNT=$(ls -1 *.tf 2>/dev/null | wc -l)
SH_COUNT=$(ls -1 *.sh 2>/dev/null | wc -l)
MD_COUNT=$(ls -1 *.md 2>/dev/null | wc -l)

echo "YAML/YML files: $YAML_COUNT"
echo "JSON files: $JSON_COUNT"
echo "Terraform files: $TF_COUNT"
echo "Shell scripts: $SH_COUNT"
echo "Documentation: $MD_COUNT"
echo "Total files: $((YAML_COUNT + JSON_COUNT + TF_COUNT + SH_COUNT + MD_COUNT))"

echo -e "\n=== Validation Results ==="
if [ $VALIDATION_ERRORS -eq 0 ]; then
    echo "✅ ALL VALIDATIONS PASSED"
    echo "Package is ready for deployment!"
else
    echo "❌ $VALIDATION_ERRORS VALIDATION ERRORS FOUND"
    echo "Please review and fix the issues above."
    exit 1
fi

echo -e "\n=== Quick Start Commands ==="
echo "1. Create namespace: kubectl create namespace qhs"
echo "2. Apply ConfigMap: kubectl apply -f 1-qhs-configmap.yaml"
echo "3. Deploy services: kubectl apply -f 2-qhs-api-deployment.yaml -f 3-qpm-deployment.yaml"
echo "4. Apply ingress: kubectl apply -f 4-qhs-ingress.yaml"
echo "5. Run smoke tests: ./10-smoke-tests.sh"
