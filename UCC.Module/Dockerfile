FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["UCC.Module/UCC.Module.csproj", "UCC.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "UCC.Module/UCC.Module.csproj"
COPY . .
WORKDIR "/src/UCC.Module"
RUN dotnet build "UCC.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "UCC.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "UCC.Module.dll"]
