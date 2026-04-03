FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/KoreNet.Payments.SA.Host.csproj"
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