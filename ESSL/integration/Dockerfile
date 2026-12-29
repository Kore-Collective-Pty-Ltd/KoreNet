# Build-only simulation producer. Repo-root context; no financial credentials,
# platform dependencies, SQL client, public endpoint or execution grants.
FROM mcr.microsoft.com/dotnet/sdk:10.0@sha256:20ea3ff66cb468380b277c332b64cf816a385e44179a11f43fbd9385de4b0f60 AS native
WORKDIR /src
COPY ALIE.Module/Services/ScenarioRiskMath.cs ALIE.Module/Services/
COPY ESSL/integration/alie-producer/ ESSL/integration/alie-producer/
RUN dotnet publish ESSL/integration/alie-producer/AlieScenarioProducer.csproj \
    -c Release -r linux-x64 --self-contained true \
    -p:InvariantGlobalization=true -o /publish

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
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
