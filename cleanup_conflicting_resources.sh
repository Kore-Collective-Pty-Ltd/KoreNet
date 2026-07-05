#!/bin/bash
# Clean up conflicting resources that prevent umbrella chart installation

echo "Checking for conflicting Helm releases..."
helm list -n default

echo ""
echo "Uninstalling individual module releases that conflict with umbrella chart..."
# Get all helm releases in default namespace
releases=$(helm list -n default -q)

for release in $releases; do
  if [ "$release" != "korenet" ]; then
    echo "Uninstalling release: $release"
    helm uninstall "$release" -n default --wait || true
  fi
done

echo ""
echo "Cleanup complete. Ready for umbrella chart deployment."
