FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["BankOnboarding.Module/BankOnboarding.Module.csproj", "BankOnboarding.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "BankOnboarding.Module/BankOnboarding.Module.csproj"
COPY . .
WORKDIR "/src/BankOnboarding.Module"
RUN dotnet build "BankOnboarding.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "BankOnboarding.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "BankOnboarding.Module.dll"]
