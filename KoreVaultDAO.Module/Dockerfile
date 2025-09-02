FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app

COPY ./publish/ /app/

EXPOSE 8080
EXPOSE 50051

ENTRYPOINT ["dotnet", "KoreVaultDAO.Module.dll"]
