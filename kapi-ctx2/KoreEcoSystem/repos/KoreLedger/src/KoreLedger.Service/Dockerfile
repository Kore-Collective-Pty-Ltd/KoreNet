# KoreLedger Service — production Dockerfile
# Build: az acr build --registry korenetsacr --image korenet/ledger:77.7.7
#        -f KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Service/Dockerfile .

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Core/KoreLedger.Core.csproj         KoreLedger.Core/
COPY KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Infrastructure/KoreLedger.Infrastructure.csproj KoreLedger.Infrastructure/
COPY KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Service/KoreLedger.Service.csproj   KoreLedger.Service/

RUN dotnet restore KoreLedger.Service/KoreLedger.Service.csproj

COPY KoreEcoSystem/repos/KoreLedger/src/ .
RUN dotnet publish KoreLedger.Service/KoreLedger.Service.csproj \
    -c Release -o /app/publish --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

RUN groupadd --system ledgergroup && \
    useradd --system --gid ledgergroup --no-create-home ledgeruser

COPY --from=build /app/publish .

ENV ASPNETCORE_HTTP_PORTS=8080
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV NO_MOCKS=true
ENV NO_STUBS=true
ENV PRODUCTION_MODE=true

# DATABASE_CONNECTION_STRING must be injected at runtime — no default
ENV DATABASE_CONNECTION_STRING=""

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD wget -qO- http://localhost:8080/health || exit 1

USER ledgeruser

ENTRYPOINT ["dotnet", "KoreLedger.Service.dll"]
