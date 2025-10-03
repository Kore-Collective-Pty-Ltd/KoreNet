FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Escrow.Module/Escrow.Module.csproj", "Escrow.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "Escrow.Module/Escrow.Module.csproj"
COPY . .
WORKDIR "/src/Escrow.Module"
RUN dotnet build "Escrow.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Escrow.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Escrow.Module.dll"]
