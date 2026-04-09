FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/KoreNet.Payments.SA.Host.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Application/KoreNet.Payments.SA.Application.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Application/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Core/KoreNet.Payments.SA.Core.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Core/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Integration/KoreNet.Payments.SA.Integration.csproj", "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Integration/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Application/KoreNet.Bankserv.SA.Application.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Application/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Core/KoreNet.Bankserv.SA.Core.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Core/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Integration/KoreNet.Bankserv.SA.Integration.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Integration/"]
COPY ["src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Application/KoreNet.Clearing.SA.Application.csproj", "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Application/"]
COPY ["src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/KoreNet.Clearing.SA.Infrastructure.csproj", "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Application/KoreNet.GLControl.SA.Application.csproj", "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Application/"]
COPY ["src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj", "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Application/KoreNet.Compliance.SA.Application.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Application/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Application/KoreNet.Treasury.SA.Application.csproj", "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Application/"]
COPY ["src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj", "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Application/KoreNet.Channel.SA.Application.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Application/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Application/KoreNet.VisibilityEngine.SA.Application.csproj", "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Application/"]
COPY ["src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/KoreNet.VisibilityEngine.SA.Infrastructure.csproj", "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/"]
COPY ["src/modules/KoreNet.Cases/KoreNet.Cases.Application/KoreNet.Cases.Application.csproj", "src/modules/KoreNet.Cases/KoreNet.Cases.Application/"]
COPY ["src/modules/KoreNet.Cases/KoreNet.Cases.Core/KoreNet.Cases.Core.csproj", "src/modules/KoreNet.Cases/KoreNet.Cases.Core/"]
COPY ["src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj", "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Application/KoreNet.Approvals.Application.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Application/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Core/KoreNet.Approvals.Core.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Core/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/KoreNet.Approvals.Infrastructure.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/"]
COPY ["src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Core/KoreNet.Clearing.SA.Core.csproj", "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Core/"]
COPY ["src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Core/KoreNet.GLControl.SA.Core.csproj", "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Core/"]
COPY ["src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Core/KoreNet.Compliance.SA.Core.csproj", "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Core/"]
COPY ["src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Core/KoreNet.Treasury.SA.Core.csproj", "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Core/"]
COPY ["src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Core/KoreNet.Channel.SA.Core.csproj", "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Core/"]
COPY ["src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Core/KoreNet.VisibilityEngine.SA.Core.csproj", "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Core/"]
COPY ["src/KoreNet.Persistence.Postgres/KoreNet.Persistence.Postgres.csproj", "src/KoreNet.Persistence.Postgres/"]
RUN dotnet restore "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/KoreNet.Payments.SA.Host.csproj"
COPY . .
WORKDIR "/src/src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host"
RUN dotnet build "KoreNet.Payments.SA.Host.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Payments.SA.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV CATEGORY=financial
ENTRYPOINT ["dotnet", "KoreNet.Payments.SA.Host.dll"]
