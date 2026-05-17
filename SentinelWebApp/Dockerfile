FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY ["SentinelWebApp/SentinelWebApp.csproj", "SentinelWebApp/"]
COPY ["Sentinel.Core.Client/Sentinel.Core.Client.csproj", "Sentinel.Core.Client/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet workload restore "SentinelWebApp/SentinelWebApp.csproj"
RUN dotnet restore "SentinelWebApp/SentinelWebApp.csproj"
COPY SentinelWebApp/ SentinelWebApp/
COPY Sentinel.Core/Models/ Sentinel.Core/Models/
COPY Sentinel.Core.Client/ Sentinel.Core.Client/
COPY Fabric.Data/ Fabric.Data/
WORKDIR "/src/SentinelWebApp"
RUN dotnet publish "SentinelWebApp.csproj" -c Release -o /app/publish

FROM nginx:alpine
COPY --from=build /app/publish/wwwroot /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
