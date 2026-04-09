FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 5023

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["GlobalMesh.Module.csproj", "./"]
RUN dotnet restore "./GlobalMesh.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "GlobalMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GlobalMesh.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "GlobalMesh.Module.dll"]
