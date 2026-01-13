FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

COPY ["src/KoreNet.Forensics/KoreNet.Forensics.csproj", "src/KoreNet.Forensics/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

RUN dotnet restore "src/KoreNet.Forensics/KoreNet.Forensics.csproj"

COPY . .
WORKDIR "/src/src/KoreNet.Forensics"
RUN dotnet build "KoreNet.Forensics.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Forensics.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreNet.Forensics.dll"]
