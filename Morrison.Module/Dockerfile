FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Morrison.Module/Morrison.Module.csproj", "Morrison.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "Morrison.Module/Morrison.Module.csproj"
COPY . .
WORKDIR "/src/Morrison.Module"
RUN dotnet build "Morrison.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Morrison.Module.csproj" -c Release -o /app/publish /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=remainder
ENTRYPOINT ["dotnet", "Morrison.Module.dll"]
