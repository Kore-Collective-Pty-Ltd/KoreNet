FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY ["src/modules/KoreNet.Workspace/KoreNet.Workspace.Host/KoreNet.Workspace.Host.csproj", "src/modules/KoreNet.Workspace/KoreNet.Workspace.Host/"]
COPY ["src/modules/KoreNet.Workspace/KoreNet.Workspace.Application/KoreNet.Workspace.Application.csproj", "src/modules/KoreNet.Workspace/KoreNet.Workspace.Application/"]
COPY ["src/modules/KoreNet.Workspace/KoreNet.Workspace.Infrastructure/KoreNet.Workspace.Infrastructure.csproj", "src/modules/KoreNet.Workspace/KoreNet.Workspace.Infrastructure/"]
COPY ["src/modules/KoreNet.Workspace/KoreNet.Workspace.Core/KoreNet.Workspace.Core.csproj", "src/modules/KoreNet.Workspace/KoreNet.Workspace.Core/"]

RUN dotnet restore "src/modules/KoreNet.Workspace/KoreNet.Workspace.Host/KoreNet.Workspace.Host.csproj"

COPY src/modules/KoreNet.Workspace/ src/modules/KoreNet.Workspace/
WORKDIR "/src/src/modules/KoreNet.Workspace/KoreNet.Workspace.Host"
RUN dotnet build "KoreNet.Workspace.Host.csproj" -c Release -o /app/build
RUN dotnet publish "KoreNet.Workspace.Host.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080

ENV ASPNETCORE_HTTP_PORTS=8080

COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.Workspace.Host.dll"]