FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Common.Eventing/Common.Eventing.csproj", "Common.Eventing/"]
COPY ["Settlement.StateMachine/Settlement.StateMachine.csproj", "Settlement.StateMachine/"]
RUN dotnet restore "Settlement.StateMachine/Settlement.StateMachine.csproj"
COPY Common.Eventing/ Common.Eventing/
COPY Settlement.StateMachine/ Settlement.StateMachine/
WORKDIR /src/Settlement.StateMachine
RUN dotnet publish "Settlement.StateMachine.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "KoreNet.Settlement.StateMachine.dll"]
