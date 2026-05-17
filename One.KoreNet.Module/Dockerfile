FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5025

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["One.KoreNet.Module/One.KoreNet.Module.csproj", "One.KoreNet.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "One.KoreNet.Module/One.KoreNet.Module.csproj"
COPY . .
WORKDIR "/src/One.KoreNet.Module"
RUN dotnet build "One.KoreNet.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "One.KoreNet.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "One.KoreNet.Module.dll"]
