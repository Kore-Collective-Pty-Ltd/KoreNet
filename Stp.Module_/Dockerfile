FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="8.0.1"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props Directory.Build.targets ./
COPY ["Stp.Module/Stp.Module.csproj", "Stp.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Stp.Module/Stp.Module.csproj"
COPY Stp.Module/ Stp.Module/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
COPY KoreNet.Common/ KoreNet.Common/
WORKDIR "/src/Stp.Module"
RUN dotnet build "Stp.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/Stp.Module"
RUN dotnet publish "Stp.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
USER $APP_UID
ENTRYPOINT ["dotnet", "Stp.Module.dll"]
