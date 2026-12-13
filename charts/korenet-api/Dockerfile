FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
# Repo-root global.json lands in /app via COPY . . and forces SDK resolution
# at container start, which crashes a runtime-only image. It is a build-time
# concern only — remove it so the muxer runs the app on the installed runtime.
ENV DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1     DOTNET_CLI_TELEMETRY_OPTOUT=1     DOTNET_NOLOGO=1     DOTNET_CLI_HOME=/tmp
LABEL version="7.7.7"
WORKDIR /app
COPY . .
RUN rm -f /app/global.json
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
