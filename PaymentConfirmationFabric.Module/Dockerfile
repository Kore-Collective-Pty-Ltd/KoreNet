FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="1.0.0"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["PaymentConfirmationFabric.Module/PaymentConfirmationFabric.Module.csproj", "PaymentConfirmationFabric.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "PaymentConfirmationFabric.Module/PaymentConfirmationFabric.Module.csproj"
COPY . .
WORKDIR "/src/PaymentConfirmationFabric.Module"
RUN dotnet build "PaymentConfirmationFabric.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "PaymentConfirmationFabric.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV CATEGORY=financial
ENTRYPOINT ["dotnet", "PaymentConfirmationFabric.Module.dll"]
