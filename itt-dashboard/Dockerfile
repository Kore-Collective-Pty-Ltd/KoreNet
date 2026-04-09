FROM nginx:alpine
LABEL version="77.7.7"

# Copy the dashboard HTML files
COPY ../itt_dashboard.html /usr/share/nginx/html/index.html
COPY details.html /usr/share/nginx/html/itt-dashboard/details.html
COPY payments.html /usr/share/nginx/html/itt-dashboard/payments.html
COPY crypto.html /usr/share/nginx/html/itt-dashboard/crypto.html
COPY bonds.html /usr/share/nginx/html/itt-dashboard/bonds.html
COPY cards.html /usr/share/nginx/html/itt-dashboard/cards.html
COPY itt_dashboard_integration.py /app/
COPY update_itt_dashboard_all_transfers.py /app/

# Install Python for dashboard updates
RUN apk add --no-cache python3 py3-pip

# Create update script
RUN echo '#!/bin/sh' > /usr/local/bin/update-dashboard.sh && \
    echo 'cd /app && python3 update_itt_dashboard_all_transfers.py' >> /usr/local/bin/update-dashboard.sh && \
    echo 'cp itt_dashboard.html /usr/share/nginx/html/index.html' >> /usr/local/bin/update-dashboard.sh && \
    chmod +x /usr/local/bin/update-dashboard.sh

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
