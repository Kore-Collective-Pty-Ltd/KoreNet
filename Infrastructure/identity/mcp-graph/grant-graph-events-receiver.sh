#!/usr/bin/env bash
# =============================================================================
# mcp-graph identity — grant "Azure Service Bus Data Receiver" on
# korenet-graph-events so teams-inbound-responder can CONSUME the topic.
# -----------------------------------------------------------------------------
# Doctrine: least-privilege data-plane RBAC. Every mutating step is commented
# out — uncomment to run after review (same convention as
# Infrastructure/identity/korenet-deploy/apply.sh).
#
# Target identity : SP objectId de95218f-d896-46d4-b41a-36334ec1fde6
#                   (the app behind workload identity mcp-graph-sa /
#                   client-id 9af5cceb-3e55-4f49-9d70-8d5dadfd7e05)
# Current grants  : "Azure Service Bus Data Sender" on korenet-servicebus-premium
# Missing grant   : "Azure Service Bus Data Receiver" on korenet-servicebus-premium
#                   (precedent: korenet-deploy 19dc8c12 + mcp-eventbus ae94bf14)
# Scope           : korenet-servicebus-premium namespace (topic-scoped grant is also
#                   valid — narrow to the topic if policy requires)
# Propagation     : ~5-10 min. Grant BEFORE enabling teams-inbound-responder.
# =============================================================================
set -euo pipefail

SP_OBJECT_ID="de95218f-d896-46d4-b41a-36334ec1fde6"
SB_NS="/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.ServiceBus/namespaces/korenet-servicebus-premium"
TOPIC_SCOPE="${SB_NS}/topics/korenet-graph-events"

echo "== Verify current grants (expect Sender only) =="
# az role assignment list --assignee "$SP_OBJECT_ID" --scope "$SB_NS" -o table

echo "== Grant Data Receiver on korenet-graph-events (topic scope = least privilege) =="
# az role assignment create \
#   --assignee-object-id "$SP_OBJECT_ID" \
#   --assignee-principal-type ServicePrincipal \
#   --role "Azure Service Bus Data Receiver" \
#   --scope "$TOPIC_SCOPE"

echo "== Verify =="
# az role assignment list --assignee "$SP_OBJECT_ID" --scope "$TOPIC_SCOPE" -o table

echo "Done — data-plane RBAC propagation takes ~5-10 minutes, then apply"
echo "services/teams-inbound-responder/k8s/{secretproviderclass,deployment}.yaml"
