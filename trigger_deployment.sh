#!/bin/bash

# Script to trigger manual deployment of KoreNet API after PR #460 is merged
# This uses a no-op PR approach as mentioned in the notes about GitHub Actions workflow dispatch permission errors

echo "🚀 Preparing to trigger KoreNet API deployment..."

# Create a timestamp for the branch name
TIMESTAMP=$(date +%s)
BRANCH_NAME="devin/${TIMESTAMP}-trigger-deployment"

# Create a new branch
git checkout -b $BRANCH_NAME

# Create a no-op change to trigger deployment
echo "# Deployment Trigger - $(date)" > DEPLOYMENT_TRIGGER_${TIMESTAMP}.md
echo "This file triggers a new deployment to apply the decimal/double type conversion fixes from PR #460." >> DEPLOYMENT_TRIGGER_${TIMESTAMP}.md
echo "The fixes are necessary to enable processing of the £200,000 GBP payment to BLACKSTONE UK INVESTMENTS LIMITED." >> DEPLOYMENT_TRIGGER_${TIMESTAMP}.md

# Commit and push
git add DEPLOYMENT_TRIGGER_${TIMESTAMP}.md && \
git commit -m "trigger: deploy decimal/double type conversion fixes from PR #460" && \
git push origin $BRANCH_NAME

echo "✅ Deployment trigger branch created successfully."
echo "Now create a PR using the git_create_pr command."
