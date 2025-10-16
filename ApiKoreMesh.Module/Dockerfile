FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5022

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["ApiKoreMesh.Module.csproj", "./"]
RUN dotnet restore "./ApiKoreMesh.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "ApiKoreMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "ApiKoreMesh.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "ApiKoreMesh.Module.dll"]
