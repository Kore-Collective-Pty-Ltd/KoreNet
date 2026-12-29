# Build-only simulation producer. Repo-root context; no financial credentials,
# platform dependencies, SQL client, public endpoint or execution grants.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS native
WORKDIR /src
COPY ALIE.Module/Services/ScenarioRiskMath.cs ALIE.Module/Services/
COPY ESSL/integration/alie-producer/ ESSL/integration/alie-producer/
RUN dotnet publish ESSL/integration/alie-producer/AlieScenarioProducer.csproj \
    -c Release -r linux-x64 --self-contained true \
    -p:InvariantGlobalization=true -o /publish

FROM python:3.12-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgcc-s1 libstdc++6 libssl3 zlib1g \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=native /publish /app/alie/
COPY services/kalef/essl_evaluation.py services/kalef/essl_artifacts.py /app/services/kalef/
COPY ESSL/integration/scenario_runtime.py /app/ESSL/integration/
COPY ESSL/integration/examples/za-banking-*-run.json /app/ESSL/integration/examples/
ENV PYTHONDONTWRITEBYTECODE=1 DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1
USER 65532:65532
ENTRYPOINT ["python", "/app/ESSL/integration/scenario_runtime.py"]
