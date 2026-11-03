FROM alpine:3.20

RUN apk add --no-cache squid=6.10-r0 || apk add --no-cache squid

EXPOSE 3128

COPY squid.conf /etc/squid/squid.conf

# run unprivileged, logs to stdout
USER squid
CMD ["squid", "-N", "-f", "/etc/squid/squid.conf"]
