FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src

COPY ["KoreReconcile.Services/KoreReconcile.Services.csproj", "KoreReconcile.Services/"]
COPY ["KoreReconcile.Core/KoreReconcile.Core.csproj", "KoreReconcile.Core/"]
COPY ["KoreReconcile.Data/KoreReconcile.Data.csproj", "KoreReconcile.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "KoreReconcile.Services/KoreReconcile.Services.csproj"

COPY KoreReconcile.Services/ KoreReconcile.Services/
COPY KoreReconcile.Core/ KoreReconcile.Core/
COPY KoreReconcile.Data/ KoreReconcile.Data/
COPY KoreNet.Common/ KoreNet.Common/

WORKDIR "/src/KoreReconcile.Services"
RUN dotnet build "KoreReconcile.Services.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "KoreReconcile.Services.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

USER $APP_UID
ENTRYPOINT ["dotnet", "KoreReconcile.Services.dll"]
