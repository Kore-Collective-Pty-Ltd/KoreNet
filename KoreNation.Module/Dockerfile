FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5024

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreNation.Module.csproj", "./"]
RUN dotnet restore "./KoreNation.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "KoreNation.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNation.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNation.Module.dll"]
