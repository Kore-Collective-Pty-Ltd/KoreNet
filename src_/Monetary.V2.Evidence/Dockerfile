FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["Directory.Packages.props", "./"]
COPY ["global.json", "./"]
COPY ["NuGet.config", "./"]
COPY ["src/Common.Eventing/Common.Eventing.csproj", "src/Common.Eventing/"]
COPY ["src/Monetary.V2.Evidence/Monetary.V2.Evidence.csproj", "src/Monetary.V2.Evidence/"]
RUN dotnet restore "src/Monetary.V2.Evidence/Monetary.V2.Evidence.csproj"
COPY src/Common.Eventing/ src/Common.Eventing/
COPY src/Monetary.V2.Evidence/ src/Monetary.V2.Evidence/
WORKDIR /src/src/Monetary.V2.Evidence
RUN dotnet publish "Monetary.V2.Evidence.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "KoreNet.Monetary.V2.Evidence.dll"]
