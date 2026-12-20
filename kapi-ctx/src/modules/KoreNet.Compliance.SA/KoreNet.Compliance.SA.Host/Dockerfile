FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet publish "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Host/KoreNet.Compliance.SA.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
LABEL version="7.7.7"
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV CATEGORY=financial
ENTRYPOINT ["dotnet", "KoreNet.Compliance.SA.Host.dll"]
