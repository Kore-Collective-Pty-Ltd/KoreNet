FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["PaymentFinality.Module/PaymentFinality.Module.csproj", "PaymentFinality.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]

RUN dotnet restore "PaymentFinality.Module/PaymentFinality.Module.csproj"

COPY PaymentFinality.Module/ PaymentFinality.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Shared/ KoreNet.Shared/
COPY scripts/execute_omnifinal_mx_universal_payments.py /app/scripts/

WORKDIR /src/PaymentFinality.Module
RUN dotnet build "PaymentFinality.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "PaymentFinality.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV PASA_RAIL_ENABLED=true
ENV NODE_DESK_VERIFICATION_REQUIRED=true
ENV VISIBILITY_STATE_STRICT_MODE=true
ENV LICK_AUTHENTICATION_ENABLED=true
ENV UV_BROADCAST_ENABLED=true
ENV MX_MESSAGE_FORMAT=pacs.008
ENV SETTLEMENT_TYPE=T0
ENV CLEARING_SYSTEM=SAMOS

ENTRYPOINT ["dotnet", "PaymentFinality.Module.dll"]
