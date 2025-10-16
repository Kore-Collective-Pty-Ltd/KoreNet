FROM mcr.microsoft.com/powershell:latest
WORKDIR /app
COPY korenet_full_orchestration.ps1 ./
ENTRYPOINT ["pwsh", "-File", "./korenet_full_orchestration.ps1"]
