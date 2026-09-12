# KoreBank Card Management Destinations

The authenticated `/cards/management` directory is part of the Cards module.
It provides navigation only: target systems enforce their own authentication,
authorization and card-operation approvals. No credentials, card numbers or
customer identifiers are attached to outgoing links. No POST/action API is
invoked by the directory. External availability is not asserted.

## Sources

- [Fleet inventory](../../config/fleet/service-inventory.option3.yaml): Cards,
  Card Issuance and the OneKore hub.
- [Pipeline domain map](../../config/pipeline-project-domain-map.yaml): KCM2.
- Read-only ingress snapshot, context `akskoreneet`, captured 2026-09-12 via
  Kubernetes MCP `get ingress --all-namespaces`. The observed records below
  establish declared routes, not successful authentication or correct page content.

| Host or page | Observed ingress owners |
| --- | --- |
| cards.korenet.cloud | default/ai-chat-cards; korenet/cards-portal |
| cardportal.korenet.cloud | default/cardportal; korenet/cardportal; korenetprod/cardportal |
| cards-portal.korenet.cloud | korenetprod/cards-portal |
| kcm2.korenet.cloud | default/korenet-kcm2 |
| korevirtualcardmanager.korenet.cloud | default/korevirtualcardmanager |
| virtualcards.korenet.cloud | korenet/korenet-akskoreneet-korevirtualcardmanager; korenet-umbrella/korenet-akskoreneet-korevirtualcardmanager |
| card-pairing.korenet.cloud | korenet/card-pairing-portal; korenetprod/card-pairing-portal |
| card-issuance.korenet.cloud | korenet/korenet-akskoreneet-koreone-card-issuance |
| korecard.korenet.cloud | default/korecard; korenet/korecard; korenet/korenet-akskoreneet-korecard |
| cardcorrespondence.korenet.cloud | default/cardcorrespondence |
| correspondence.korenet.cloud | korenet/korenet-akskoreneet-cardcorrespondence; korenet-umbrella/korenet-akskoreneet-cardcorrespondence |
| cardprocessor.korenet.cloud | default/cardprocessor; korenet/korenet-akskoreneet-cardprocessor |
| cardtokenvault.korenet.cloud | default/cardtokenvault; korenet/korenet-akskoreneet-cardtokenvault |
| korecardgateway.korenet.cloud | default/korecardgateway |
| cardgateway.korenet.cloud | korenet/korenet-akskoreneet-korecardgateway; korenet-umbrella/korenet-akskoreneet-korecardgateway |
| cardorchestrator.korenet.cloud | default/korenet-cardorchestrator; korenet/korecardorchestrator |
| liquiditycard.korenet.cloud | korenet/liquiditycard; korenet/korenet-akskoreneet-liquiditycard |
| korecard-grpc.korenet.cloud | default/korecard-grpc; korenet/korecard-grpc; korenet/korenet-akskoreneet-korecard-grpc |
| card-issuance-grpc.korenet.cloud | korenet/korenet-akskoreneet-koreone-card-issuance-grpc |
| api.korenet.cloud/cards-dashboard.html | default/teams-static-tabs-api-host, Exact path |

gRPC destinations are explicitly labeled as endpoints, not browser dashboards.
Multiple owners are unresolved routing conflicts; adding a link does not repair
them. Recheck ingress class, path precedence, Service selectors, EndpointSlices,
SPA/API content, workload identity and authentication before rollout. No ingress
was modified for this directory. This is coverage of identified records, not proof
that every possible card application or authenticated deep page is inventoried.

Local links include card details, linked wallets, payments, vault and profile
only when the authenticated user's module set permits them. The directory remains
available independently of the card-data backend so a failed data read cannot
hide navigation to another authorized destination.