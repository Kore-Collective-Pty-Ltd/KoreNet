FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Common.Eventing/Common.Eventing.csproj", "Common.Eventing/"]
RUN dotnet restore "Common.Eventing/Common.Eventing.csproj"
COPY Common.Eventing/ Common.Eventing/
WORKDIR /src/Common.Eventing
RUN dotnet build "Common.Eventing.csproj" -c Release -o /app/build
