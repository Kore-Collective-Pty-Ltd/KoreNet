FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "KoreTunnel.Module.csproj"
RUN dotnet build "KoreTunnel.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreTunnel.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreTunnel.Module.dll"]
