FROM mcr.microsoft.com/dotnet/aspnet:10.0-preview AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0-preview AS build
WORKDIR /src
COPY ["M1TokenDeployment.Module/M1TokenDeployment.Module.csproj", "M1TokenDeployment.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "M1TokenDeployment.Module/M1TokenDeployment.Module.csproj"
COPY . .
WORKDIR "/src/M1TokenDeployment.Module"
RUN dotnet build "M1TokenDeployment.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "M1TokenDeployment.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "M1TokenDeployment.Module.dll"]
