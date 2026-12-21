FROM mcr.microsoft.com/dotnet/aspnet:10.0@sha256:f1126d438ccc359f51cc6d4701a8deae513856cf10f5fe645d29ea6403dcac6b AS base
WORKDIR /app
EXPOSE 8443
EXPOSE 50051
EXPOSE 9090

FROM mcr.microsoft.com/dotnet/sdk:10.0@sha256:72dd743782f2ae7e5476fd64f6a460045e3998dc862218b80e6944cba79a01b0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["EdgeNode.Service/EdgeNode.Service.csproj", "EdgeNode.Service/"]
RUN dotnet restore "EdgeNode.Service/EdgeNode.Service.csproj"
COPY . .
WORKDIR "/src/EdgeNode.Service"
RUN dotnet build "EdgeNode.Service.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "EdgeNode.Service.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Security hardening
USER $APP_UID

ENV ASPNETCORE_URLS=https://+:8443
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "EdgeNode.Service.dll"]
