FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Common.Eventing/Common.Eventing.csproj", "Common.Eventing/"]
COPY ["Explorer.ApiGateway/Explorer.ApiGateway.csproj", "Explorer.ApiGateway/"]
RUN dotnet restore "Explorer.ApiGateway/Explorer.ApiGateway.csproj"
COPY Common.Eventing/ Common.Eventing/
COPY Explorer.ApiGateway/ Explorer.ApiGateway/
WORKDIR /src/Explorer.ApiGateway
RUN dotnet publish "Explorer.ApiGateway.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "KoreNet.Explorer.ApiGateway.dll"]
