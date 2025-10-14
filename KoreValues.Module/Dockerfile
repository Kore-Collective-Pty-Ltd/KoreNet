FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5003

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreValues.Module/KoreValues.Module.csproj", "KoreValues.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreValues.Module/KoreValues.Module.csproj"
COPY . .
WORKDIR "/src/KoreValues.Module"
RUN dotnet build "KoreValues.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreValues.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreValues.Module.dll"]
