FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "KoreChain.Validators/KoreChain.Validators.csproj"
COPY KoreChain.Validators/ KoreChain.Validators/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY protos/ protos/
RUN dotnet build "KoreChain.Validators/KoreChain.Validators.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreChain.Validators/KoreChain.Validators.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreChain.Validators.dll"]
