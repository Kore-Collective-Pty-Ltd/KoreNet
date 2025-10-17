FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5032

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["AzureAIFoundry.Module.csproj", "./"]
RUN dotnet restore "./AzureAIFoundry.Module.csproj"
COPY . .
RUN dotnet build "AzureAIFoundry.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "AzureAIFoundry.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "AzureAIFoundry.Module.dll"]
