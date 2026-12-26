FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["KoreSwiftNet.Module/KoreSwiftNet.Module.csproj", "KoreSwiftNet.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]

# Copy source code
COPY . .

RUN dotnet restore "KoreSwiftNet.Module/KoreSwiftNet.Module.csproj"

# Build
WORKDIR "/src/KoreSwiftNet.Module"
RUN dotnet build "KoreSwiftNet.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreSwiftNet.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
ARG SOURCE_SHA
LABEL org.opencontainers.image.revision="${SOURCE_SHA}"
ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}
WORKDIR /app
COPY --from=publish /app/publish .

# Copy XSLT transformation files
COPY --from=build /src/KoreSwiftNet.Module/Transforms ./Transforms

ENTRYPOINT ["dotnet", "KoreSwiftNet.Module.dll"]
