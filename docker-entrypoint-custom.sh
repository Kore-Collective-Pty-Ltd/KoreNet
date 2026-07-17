#!/bin/sh
set -e

# Just start nginx directly without the default entrypoint
exec nginx -g "daemon off;"
