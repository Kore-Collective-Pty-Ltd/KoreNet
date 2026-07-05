FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "Common.Fabric/Common.Fabric.csproj"
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY RailSync.Module/ RailSync.Module/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
WORKDIR "/src/Common.Fabric"
RUN dotnet build "Common.Fabric.csproj" -c Release -o /app/build
RUN mkdir -p /src/CommonFabricHost && \
	printf '%s\n' \
	'<Project Sdk="Microsoft.NET.Sdk">' \
	'  <PropertyGroup>' \
	'    <OutputType>Exe</OutputType>' \
	'    <TargetFramework>net10.0</TargetFramework>' \
	'    <Nullable>enable</Nullable>' \
	'    <ImplicitUsings>enable</ImplicitUsings>' \
	'  </PropertyGroup>' \
	'  <ItemGroup>' \
	'    <ProjectReference Include="../Common.Fabric/Common.Fabric.csproj" />' \
	'  </ItemGroup>' \
	'</Project>' > /src/CommonFabricHost/CommonFabricHost.csproj && \
	printf '%s\n' \
	'Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { timestamp = DateTimeOffset.UtcNow, severity = "INFO", source = "common-fabric", message = "Common.Fabric host started" }));' \
	'while (true)' \
	'{' \
	'    await Task.Delay(TimeSpan.FromSeconds(300));' \
	'    Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { timestamp = DateTimeOffset.UtcNow, severity = "INFO", source = "common-fabric", message = "Common.Fabric host heartbeat" }));' \
	'}' > /src/CommonFabricHost/Program.cs
WORKDIR "/src/CommonFabricHost"
RUN dotnet publish "CommonFabricHost.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "CommonFabricHost.dll"]
