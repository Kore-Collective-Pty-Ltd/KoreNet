FROM python:3.12-alpine

RUN adduser -D -u 10001 guard

WORKDIR /app
# build context = this directory (kept tiny deliberately)
COPY main.py .

USER 10001
EXPOSE 8443
CMD ["python", "-u", "main.py"]
