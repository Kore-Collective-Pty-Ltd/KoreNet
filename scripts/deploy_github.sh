#!/bin/bash

set -e

REPO_URL="https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git"
DEPLOY_DIR="/tmp/deploy_repo"

rm -rf $DEPLOY_DIR
git clone $REPO_URL $DEPLOY_DIR

cd $DEPLOY_DIR


echo "Building Docker images..."
cd Infrastructure
docker compose build

echo "Pushing images to GitHub Container Registry..."
echo "Note: Skipping push - requires registry authentication"
# docker compose push

echo "Installing Helm chart..."
helm upgrade --install korenet-umbrella helm/korenet-umbrella/ --namespace korenet-prod --create-namespace

echo "Deployment complete!"
