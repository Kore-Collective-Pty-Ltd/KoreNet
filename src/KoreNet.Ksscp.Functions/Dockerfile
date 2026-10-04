FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY ["src/KoreNet.Ksscp.Functions/KoreNet.Ksscp.Functions.csproj", "src/KoreNet.Ksscp.Functions/"]
COPY ["src/KoreNet.Ksscp/KoreNet.Ksscp.csproj", "src/KoreNet.Ksscp/"]
RUN dotnet restore "src/KoreNet.Ksscp.Functions/KoreNet.Ksscp.Functions.csproj"

COPY src/KoreNet.Ksscp.Functions/ src/KoreNet.Ksscp.Functions/
COPY src/KoreNet.Ksscp/ src/KoreNet.Ksscp/
WORKDIR "/src/src/KoreNet.Ksscp.Functions"
RUN dotnet publish "KoreNet.Ksscp.Functions.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated10.0
WORKDIR /home/site/wwwroot
ENV AzureWebJobsScriptRoot=/home/site/wwwroot \
    AzureFunctionsJobHost__Logging__Console__IsEnabled=true
COPY --from=build /app/publish .
