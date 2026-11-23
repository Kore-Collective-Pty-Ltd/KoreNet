FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY ["KoreDoctor.Module/KoreDoctor.Module.csproj", "KoreDoctor.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreDoctor.Module/KoreDoctor.Module.csproj"
COPY . .
WORKDIR "/src/KoreDoctor.Module"
RUN dotnet build "KoreDoctor.Module.csproj" -c Release -o /app/build
RUN dotnet publish "KoreDoctor.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreDoctor.Module.dll"]
