FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src
COPY ["src/KoreNet.ForensicPack/KoreNet.ForensicPack.csproj", "src/KoreNet.ForensicPack/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "src/KoreNet.ForensicPack/KoreNet.ForensicPack.csproj"
COPY src/KoreNet.ForensicPack/ src/KoreNet.ForensicPack/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
WORKDIR "/src/src/KoreNet.ForensicPack"
RUN dotnet build "KoreNet.ForensicPack.csproj" -c Release -o /app/build
RUN dotnet publish "KoreNet.ForensicPack.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 80
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.ForensicPack.dll"]
