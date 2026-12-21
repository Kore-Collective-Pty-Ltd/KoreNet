# Umbrella API - Delegated reads and failure audit
FROM mcr.microsoft.com/dotnet/aspnet:10.0@sha256:6a94333d37514e385650a3c81a55e5350b67253dbe136e9cf17e499c35606a8c AS native-support
USER 0
RUN mkdir -p /native-root /native-status && for package in libc6 zlib1g; do dpkg-query -s "$package" >> /native-status/status; printf '\n' >> /native-status/status; dpkg-query -L "$package" | while IFS= read -r path; do case "$path" in /usr/lib/*|/usr/lib64/*|/lib/*|/lib64/*|/usr/share/doc/*) if [ -f "$path" ] || [ -L "$path" ]; then cp -a --parents "$path" /native-root/; fi ;; esac; done; done
FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled-extra@sha256:6385dc0eaef704fad88d3f65c334e791a371bbe448f52ca39d83d2df49251e28 AS runtime

FROM mcr.microsoft.com/dotnet/sdk:10.0@sha256:2fa828c68761b1b8c23d7662dc134421b9d3b59fe1425fdbc80804e390cdb24d AS build
WORKDIR /src

COPY UmbrellaApi.csproj ./
RUN dotnet restore UmbrellaApi.csproj
COPY Program.cs ReadBackend.cs FailureAudit.cs ./
RUN dotnet publish UmbrellaApi.csproj -c Release --no-restore -o /app/publish
COPY --from=runtime /var/lib/dpkg/status /runtime-status
COPY --from=native-support /native-status/status /native-status
RUN awk 'BEGIN {RS=""; ORS="\n\n"} FNR==NR {replaced[$2]=1; next} !($2 in replaced) {print}' /native-status /runtime-status > /merged-status && cat /native-status >> /merged-status

FROM runtime AS final
LABEL org.korenet.delivery.profile="omegafinal" \
	org.korenet.branding.profile="omega_full" \
	org.korenet.brand="KoreNet" \
	org.korenet.sovereignty="sovereign" \
	org.korenet.release.status="partial-read-backend"
USER 0
WORKDIR /app
COPY --from=build /app/publish .
COPY --from=native-support /native-root/ /
COPY --from=build /merged-status /var/lib/dpkg/status

USER 1654
EXPOSE 8080
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_URLS=http://+:8080
ENV UMBRELLA_EXTERNAL_DISPATCH_MODE=APPROVAL_REQUIRED

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 CMD ["dotnet", "UmbrellaApi.dll", "--healthcheck"]
ENTRYPOINT ["dotnet", "UmbrellaApi.dll"]
