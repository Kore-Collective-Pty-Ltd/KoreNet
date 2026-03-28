FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
LABEL version="77.7.7"
WORKDIR /app
COPY . .
EXPOSE 80
ENTRYPOINT ["dotnet", "CryptoHost.Service.dll"]
