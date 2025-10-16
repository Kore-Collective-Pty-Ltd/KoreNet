FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5020

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Hummingbird.Module.csproj", "./"]
RUN dotnet restore "./Hummingbird.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "Hummingbird.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Hummingbird.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Hummingbird.Module.dll"]
