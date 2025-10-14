FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "KoreMesh.Module.csproj"
RUN dotnet build "KoreMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreMesh.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreMesh.Module.dll"]
