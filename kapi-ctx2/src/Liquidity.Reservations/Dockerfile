FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Common.Eventing/Common.Eventing.csproj", "Common.Eventing/"]
COPY ["Liquidity.Reservations/Liquidity.Reservations.csproj", "Liquidity.Reservations/"]
RUN dotnet restore "Liquidity.Reservations/Liquidity.Reservations.csproj"
COPY Common.Eventing/ Common.Eventing/
COPY Liquidity.Reservations/ Liquidity.Reservations/
WORKDIR /src/Liquidity.Reservations
RUN dotnet publish "Liquidity.Reservations.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "KoreNet.Liquidity.Reservations.dll"]
