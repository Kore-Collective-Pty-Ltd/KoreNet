# GENERATED Dockerfile — produced by remediate_estate_gaps.py
# Review entrypoint and secrets before any deployment.
FROM mcr.microsoft.com/azure-functions/dotnet:4
ENV AzureWebJobsScriptRoot=/home/site/wwwroot
COPY . /home/site/wwwroot
RUN if [ -f /home/site/wwwroot/requirements.txt ]; then pip install --no-cache-dir -r /home/site/wwwroot/requirements.txt; fi
