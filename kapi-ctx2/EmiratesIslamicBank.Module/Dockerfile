FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "EmiratesIslamicBank.Module/EmiratesIslamicBank.Module.csproj" --locked-mode \
	&& dotnet publish "EmiratesIslamicBank.Module/EmiratesIslamicBank.Module.csproj" \
		-c Release -o /app/publish --no-restore /p:UseAppHost=false
FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
USER $APP_UID
ENTRYPOINT ["dotnet", "EmiratesIslamicBank.Module.dll"]
