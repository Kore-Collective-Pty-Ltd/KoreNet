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
RUN printf '%s\n' \
	'Console.WriteLine($"{\"timestamp\":\"{DateTimeOffset.UtcNow:O}\",\"severity\":\"INFO\",\"source\":\"common-fabric\",\"message\":\"Common.Fabric host started\"}");' \
	'while (true)' \
	'{' \
	'    await Task.Delay(TimeSpan.FromSeconds(300));' \
	'    Console.WriteLine($"{\"timestamp\":\"{DateTimeOffset.UtcNow:O}\",\"severity\":\"INFO\",\"source\":\"common-fabric\",\"message\":\"Common.Fabric host heartbeat\"}");' \
	'}' > Program.cs
RUN dotnet build "Common.Fabric.csproj" -c Release -o /app/build /p:OutputType=Exe
RUN dotnet publish "Common.Fabric.csproj" -c Release -o /app/publish /p:OutputType=Exe

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "Common.Fabric.dll"]
