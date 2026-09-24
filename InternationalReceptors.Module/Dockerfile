FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["InternationalReceptors.Module/InternationalReceptors.Module.csproj", "InternationalReceptors.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "InternationalReceptors.Module/InternationalReceptors.Module.csproj"
COPY InternationalReceptors.Module/ InternationalReceptors.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/Protos/ Fabric.Data/Protos/
WORKDIR "/src/InternationalReceptors.Module"
RUN dotnet build "InternationalReceptors.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "InternationalReceptors.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "InternationalReceptors.Module.dll"]
