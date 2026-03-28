FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreNet.WCF.csproj", "./"]
RUN dotnet restore "KoreNet.WCF.csproj"
COPY . .
RUN dotnet build "KoreNet.WCF.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.WCF.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.WCF.dll"]
