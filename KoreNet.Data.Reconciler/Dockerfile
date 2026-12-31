# Build from the repository root using the project's declared .NET 10 SDK.
# This image is build-verified only; deploying or running database jobs remains governed.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props Directory.Build.targets ./
COPY KoreNet.Data.Reconciler/ KoreNet.Data.Reconciler/
RUN dotnet publish "KoreNet.Data.Reconciler/KoreNet.Data.Reconciler.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/runtime:10.0
WORKDIR /app
COPY --from=build /app/publish .
USER $APP_UID
ENTRYPOINT ["dotnet", "KoreNet.Data.Reconciler.dll"]
