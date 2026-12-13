FROM mcr.microsoft.com/dotnet/sdk:10.0 AS runtime
# Non-root runtime identity has no writable $HOME; skip CLI first-use setup
# (would try to create /.dotnet and crash) and give CLI state a writable dir.
ENV DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1     DOTNET_CLI_TELEMETRY_OPTOUT=1     DOTNET_NOLOGO=1     DOTNET_CLI_HOME=/tmp
LABEL version="7.7.7"
WORKDIR /app
COPY . .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
