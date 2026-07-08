# Runtime-only image — app is pre-published locally (dotnet publish -c Release).
# Mirrors MSTeamsNotification.Module/Dockerfile's base stage exactly.
FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble
LABEL version="80.0.9"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

RUN apt-get update && apt-get install -y \
    curl \
    wget \
    netcat-openbsd \
    dnsutils \
    && rm -rf /var/lib/apt/lists/*

ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080

COPY app/ .
ENTRYPOINT ["dotnet", "MSTeamsNotification.Module.dll"]
