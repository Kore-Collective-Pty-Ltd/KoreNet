FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Common.Eventing/Common.Eventing.csproj", "Common.Eventing/"]
COPY ["Settlement.RoutePlanner/Settlement.RoutePlanner.csproj", "Settlement.RoutePlanner/"]
RUN dotnet restore "Settlement.RoutePlanner/Settlement.RoutePlanner.csproj"
COPY Common.Eventing/ Common.Eventing/
COPY Settlement.RoutePlanner/ Settlement.RoutePlanner/
WORKDIR /src/Settlement.RoutePlanner
RUN dotnet publish "Settlement.RoutePlanner.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "KoreNet.Settlement.RoutePlanner.dll"]
