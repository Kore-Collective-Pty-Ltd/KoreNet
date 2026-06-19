#!/bin/bash


HELM_DIR="Infrastructure/helm/korenet-umbrella"
CHART_LOCK="$HELM_DIR/Chart.lock"
CHARTS_DIR="$HELM_DIR/charts"

echo "🔍 Scanning for conflicted files..."
CONFLICTED_FILES=$(git status --porcelain | grep '^UU' | awk '{print $2}')

for FILE in $CONFLICTED_FILES; do
  if [[ "$FILE" == *.tgz ]]; then
    echo "📦 Resolving binary conflict in $FILE"
    git checkout --theirs "$FILE"
    git add "$FILE"
  fi
done

if echo "$CONFLICTED_FILES" | grep -q "Chart.lock"; then
  echo "🗑 Removing conflicted Chart.lock"
  rm -f "$CHART_LOCK"

  echo "🔁 Running 'helm dependency update' to regenerate Chart.lock"
  helm dependency update "$HELM_DIR"

  echo "📥 Staging new Chart.lock"
  git add "$CHART_LOCK"
fi

echo "📦 Staging all other resolved files"
git add .

echo "✅ Committing resolution"
git commit -m "Auto-resolve: Helm chart conflicts resolved (Chart.lock + .tgz files)"

echo "🧪 Helm lint check:"
helm lint "$HELM_DIR"

echo "🎉 Conflict resolution completed successfully!"
