FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "KoreChain.Validators.csproj"
RUN dotnet build "KoreChain.Validators.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreChain.Validators.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreChain.Validators.dll"]
