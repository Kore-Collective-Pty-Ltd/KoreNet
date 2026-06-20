# Archived GitHub Actions deploy workflows

These workflows are **not executed**. GitHub Actions is not used for production deploy.

**Deploy path:** Azure DevOps Pipelines with GitHub as source:

- `pipelines/go-live-korenet-api.yml` — KoreNet.API (.NET) rollout
- `pipelines/go-live-fastapi-containerapp.yml` — FastAPI Container App bridge (504 repair path)

Or local runbooks: `Scripts/manual-rollout-korenet-api.sh`, `Scripts/manual-repair-fastapi-containerapp.sh`.

Files kept here for reference only. Do not move back to `.github/workflows/`.
