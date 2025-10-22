FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
WORKDIR /src/Common.Fabric
RUN dotnet restore "Common.Fabric.csproj"
RUN dotnet build "Common.Fabric.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Common.Fabric.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Common.Fabric.dll"]
