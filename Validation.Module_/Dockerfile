FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5030

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Validation.Module/Validation.Module.csproj", "Validation.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Validation.Module/Validation.Module.csproj"
COPY . .
WORKDIR /src/Validation.Module
RUN dotnet build "Validation.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Validation.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Validation.Module.dll"]
