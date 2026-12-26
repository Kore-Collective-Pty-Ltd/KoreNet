#!/usr/bin/env bash

set -euo pipefail

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <source-manifest> <rendered-manifest> <variable> [<variable> ...]" >&2
  exit 64
fi

source_manifest="$1"
rendered_manifest="$2"
shift 2

if [[ ! -f "$source_manifest" ]]; then
  echo "Manifest not found: $source_manifest" >&2
  exit 66
fi

substitution_variables=()
for variable_name in "$@"; do
  if [[ ! "$variable_name" =~ ^[A-Z][A-Z0-9_]*$ ]]; then
    echo "Invalid substitution variable name: $variable_name" >&2
    exit 64
  fi
  if [[ -z "${!variable_name:-}" ]]; then
    echo "Required substitution variable is empty: $variable_name" >&2
    exit 78
  fi
  substitution_variables+=("\${${variable_name}}")
done

mkdir -p "$(dirname "$rendered_manifest")"
envsubst "${substitution_variables[*]}" < "$source_manifest" > "$rendered_manifest"

if [[ ! -s "$rendered_manifest" ]]; then
  echo "Rendered manifest is empty: $rendered_manifest" >&2
  exit 65
fi

if grep -nE '\$\{[^}]+\}' "$rendered_manifest"; then
  echo "Unresolved placeholders remain in $rendered_manifest" >&2
  exit 78
fi
