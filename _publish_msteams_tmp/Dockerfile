FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
RUN apt-get update && apt-get install -y curl wget && rm -rf /var/lib/apt/lists/*
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV ASPNETCORE_HTTP_PORTS=8080
COPY . .
ENTRYPOINT ["dotnet", "MSTeamsNotification.Module.dll"]
