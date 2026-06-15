#!/bin/bash

set -euo pipefail

echo "🚀 Installing KoreNet AutoHeal System Services"
echo "=" * 80

echo "📋 Installing systemd service files..."
sudo cp /home/ubuntu/repos/KoreNet/ops/systemd/korenet-dashboard.service /etc/systemd/system/
sudo cp /home/ubuntu/repos/KoreNet/ops/systemd/korenet-prometheus-exporter.service /etc/systemd/system/

echo "🔄 Reloading systemd daemon..."
sudo systemctl daemon-reload

echo "✅ Enabling services..."
sudo systemctl enable korenet-dashboard.service
sudo systemctl enable korenet-prometheus-exporter.service

echo "🚀 Starting services..."
sudo systemctl start korenet-dashboard.service
sudo systemctl start korenet-prometheus-exporter.service

echo ""
echo "📊 Service Status:"
echo ""
sudo systemctl status korenet-dashboard.service --no-pager | head -n 10
echo ""
sudo systemctl status korenet-prometheus-exporter.service --no-pager | head -n 10

echo ""
echo "=" * 80
echo "✅ Installation Complete!"
echo ""
echo "📊 Monitoring Dashboard: http://localhost:8088"
echo "📈 Prometheus Metrics: http://localhost:9090/metrics"
echo ""
echo "To view logs:"
echo "  sudo journalctl -u korenet-dashboard.service -f"
echo "  sudo journalctl -u korenet-prometheus-exporter.service -f"
echo ""
