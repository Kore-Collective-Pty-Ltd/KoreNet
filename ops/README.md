# KoreNet AutoHeal System - Deployment Guide

## Overview

The KoreNet AutoHeal system provides automated SSL/x509 certificate repair, Root CA installation, API health monitoring, and self-healing capabilities for KoreVault infrastructure.

**Version:** 2.0  
**Author:** KoreOps Security Automation Team  
**Last Updated:** 2025-10-12

## Features

- ✅ Automated SSL certificate validation and repair
- ✅ Malformed certificate detection and backup
- ✅ KoreNet Root CA automatic installation
- ✅ API health monitoring with automatic rollback
- ✅ Docker Compose service management
- ✅ Cron-based self-healing (every 6 hours)
- ✅ Comprehensive logging and audit trails
- ✅ Rollback capability with state tracking

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  KoreNet AutoHeal System                │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌───────────────────┐      ┌─────────────────────┐   │
│  │  Cron Scheduler   │─────▶│  diag-api-autoheal  │   │
│  │  (Every 6 hours)  │      │     .sh             │   │
│  └───────────────────┘      └──────────┬──────────┘   │
│                                        │               │
│                             ┌──────────▼──────────┐    │
│                             │  Certificate Scan   │    │
│                             │  & Validation       │    │
│                             └──────────┬──────────┘    │
│                                        │               │
│                             ┌──────────▼──────────┐    │
│                             │  Root CA Install    │    │
│                             │  & Verification     │    │
│                             └──────────┬──────────┘    │
│                                        │               │
│                             ┌──────────▼──────────┐    │
│                             │  API Health Check   │    │
│                             └──────────┬──────────┘    │
│                                        │               │
│                          ┌─────────────▼────────────┐  │
│                          │   Failure Detected?      │  │
│                          └────┬─────────────┬───────┘  │
│                               │             │          │
│                          YES  │             │  NO      │
│                               │             │          │
│                    ┌──────────▼────┐        │          │
│                    │ rollback-api   │        │          │
│                    │    .sh         │        │          │
│                    └──────────┬─────┘        │          │
│                               │              │          │
│                          ┌────▼──────────────▼───┐     │
│                          │  Docker Compose       │     │
│                          │  Service Deploy       │     │
│                          └───────────────────────┘     │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## Directory Structure

```
/home/ubuntu/repos/KoreNet/ops/
├── scripts/
│   ├── diag-api-autoheal.sh     # Main auto-healing script
│   └── rollback-api.sh           # Rollback & recovery script
├── docker-compose.yml            # Service orchestration
├── logs/                         # Application logs
└── README.md                     # This file

/etc/cron.d/
└── korenet-autoheal             # Cron job configuration

/var/log/korenet/
├── diag-cert-autoheal.log       # AutoHeal execution log
└── rollback-api.log              # Rollback execution log
```

## Installation

### Prerequisites

- Ubuntu/Debian/Amazon Linux 2
- Root or sudo access
- Internet connectivity for CA downloads

### System Dependencies

All required dependencies are automatically checked and installed:
- `openssl` - Certificate management
- `curl` - HTTP operations
- `docker` - Container orchestration
- `cron` - Scheduled execution
- `ca-certificates` - Certificate authority bundle

### Deployment Steps

1. **Clone or Update Repository:**
   ```bash
   cd /home/ubuntu/repos/KoreNet
   git pull origin main
   ```

2. **Verify Scripts Are Executable:**
   ```bash
   chmod +x ops/scripts/diag-api-autoheal.sh
   chmod +x ops/scripts/rollback-api.sh
   ```

3. **Verify Cron Configuration:**
   ```bash
   sudo cat /etc/cron.d/korenet-autoheal
   ```

4. **Check Cron Service:**
   ```bash
   sudo systemctl status cron
   ```

5. **Manual Test Run (Optional):**
   ```bash
   sudo /home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh
   ```

## Configuration

### Environment Variables

Set these in your environment or Docker Compose file:

```bash
# PostgreSQL Configuration
export POSTGRES_USER="korenet"
export POSTGRES_PASSWORD="<secure-password>"
export FABRIC_DB_CONNECTION="Host=postgres;Port=5432;Database=korenet;Username=korenet;Password=<password>"

# Certificate Configuration
export CERT_PASSWORD="<pfx-password>"
```

### Customizing Endpoints

Edit the script variables at the top of `diag-api-autoheal.sh`:

```bash
REMOTE_CA_URL="https://korenet.global/ca/korenet-root-ca.pem"
TARGET_API="https://diag-api.korenet.local/health"
```

### Adjusting Cron Schedule

Edit `/etc/cron.d/korenet-autoheal`:

```cron
# Run every 6 hours (default)
0 */6 * * * root /home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh

# Run every hour (alternative)
0 * * * * root /home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh

# Run daily at 2 AM (alternative)
0 2 * * * root /home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh
```

After editing, reload cron:
```bash
sudo systemctl restart cron
```

## Operation

### Automatic Execution

The system runs automatically every 6 hours via cron. No manual intervention required.

### Manual Execution

To manually trigger a healing cycle:

```bash
sudo /home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh
```

To manually trigger a rollback:

```bash
sudo /home/ubuntu/repos/KoreNet/ops/scripts/rollback-api.sh
```

### Monitoring

View real-time logs:

```bash
# AutoHeal logs
sudo tail -f /var/log/korenet/diag-cert-autoheal.log

# Rollback logs
sudo tail -f /var/log/korenet/rollback-api.log

# Last 50 lines
sudo tail -n 50 /var/log/korenet/diag-cert-autoheal.log
```

### Log Output Examples

**Successful Healing Cycle:**
```
2025-10-12 06:00:00 | 🛠 Starting KoreNet Auto-Healing Certificate Monitor...
2025-10-12 06:00:01 | 📋 Refreshing system CA certificates...
2025-10-12 06:00:02 | 🔍 Scanning for malformed certificates...
2025-10-12 06:00:02 | ✓ No malformed certificates found
2025-10-12 06:00:03 | 🔐 Checking KoreNet Root CA installation...
2025-10-12 06:00:03 | ✓ KoreNet Root CA already installed
2025-10-12 06:00:04 | 🔍 Verifying KoreNet CA integrity...
2025-10-12 06:00:04 | ✓ KoreNet CA is valid
2025-10-12 06:00:05 | 🌐 Testing SSL connectivity to https://diag-api.korenet.local/health...
2025-10-12 06:00:06 | ✓ SSL connectivity verified
2025-10-12 06:00:07 | 🚀 Deploying services via docker-compose...
2025-10-12 06:00:15 | ✓ Services deployed successfully
2025-10-12 06:00:20 | 🏥 Performing final health check...
2025-10-12 06:00:21 | ✅ Auto-heal cycle completed successfully - System healthy
```

## Validation

### Check Certificate Installation

```bash
# List installed certificates
ls -la /etc/ssl/certs/korenet-root-ca*

# Verify certificate validity
openssl x509 -in /etc/ssl/certs/korenet-root-ca.pem -noout -text

# Check certificate expiration
openssl x509 -in /etc/ssl/certs/korenet-root-ca.pem -noout -enddate
```

### Test API Health

```bash
# Direct health check
curl -fsSL --cacert /etc/ssl/certs/korenet-root-ca.pem https://diag-api.korenet.local/health

# Or via localhost
curl -fsSL http://localhost:8080/health
```

### Verify Docker Services

```bash
cd /home/ubuntu/repos/KoreNet/ops
docker compose ps
docker compose logs diag-api
docker compose logs fabric-data
```

### Check Cron Job Status

```bash
# List cron jobs
sudo crontab -l

# Check cron logs
sudo journalctl -u cron -f

# Verify cron file exists
ls -la /etc/cron.d/korenet-autoheal
```

## Troubleshooting

### Issue: Certificates Not Installing

**Symptoms:** Repeated download failures, CA not found

**Solution:**
```bash
# Check internet connectivity
curl -I https://korenet.global

# Manually download and install
sudo curl -fsSL https://korenet.global/ca/korenet-root-ca.pem -o /usr/local/share/ca-certificates/korenet-root-ca.crt
sudo update-ca-certificates
```

### Issue: API Health Checks Failing

**Symptoms:** Rollback triggers repeatedly

**Solution:**
```bash
# Check Docker services
cd /home/ubuntu/repos/KoreNet/ops
docker compose ps
docker compose logs --tail=100

# Restart services
docker compose down
docker compose up -d

# Check port availability
netstat -tlnp | grep -E '8080|5001'
```

### Issue: Cron Not Running

**Symptoms:** No automatic healing cycles

**Solution:**
```bash
# Check cron service
sudo systemctl status cron

# Restart cron
sudo systemctl restart cron

# Verify cron file permissions (must be 644)
ls -la /etc/cron.d/korenet-autoheal
sudo chmod 644 /etc/cron.d/korenet-autoheal

# Test cron file syntax
sudo run-parts --test /etc/cron.d/
```

### Issue: Rollback Failures

**Symptoms:** Services won't restart after rollback

**Solution:**
```bash
# Check for backup files
ls -la /home/ubuntu/repos/KoreNet/ops/docker-compose.backup.yml

# Manually restore
cd /home/ubuntu/repos/KoreNet/ops
cp docker-compose.backup.yml docker-compose.yml
docker compose up -d

# Check disk space
df -h
docker system df
```

### Issue: Log Files Growing Too Large

**Solution:**
```bash
# Rotate logs manually
sudo logrotate -f /etc/logrotate.d/korenet

# Or truncate
sudo truncate -s 0 /var/log/korenet/diag-cert-autoheal.log
```

## Security Considerations

- All scripts run as root via cron for system-level operations
- Sensitive data (passwords, keys) should be stored in environment variables
- Logs may contain sensitive information - restrict access:
  ```bash
  sudo chmod 640 /var/log/korenet/*.log
  sudo chown root:adm /var/log/korenet/*.log
  ```
- Certificate backups are time-stamped to prevent accidental overwrites
- Rollback operations use a stack-based approach to maintain state consistency

## Maintenance

### Log Rotation

Create `/etc/logrotate.d/korenet`:

```
/var/log/korenet/*.log {
    daily
    missingok
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 root adm
    sharedscripts
    postrotate
        systemctl reload cron > /dev/null 2>&1 || true
    endscript
}
```

### Certificate Expiration Monitoring

Add to cron for monthly checks:

```bash
# Add to /etc/cron.d/korenet-autoheal
0 0 1 * * root openssl x509 -in /etc/ssl/certs/korenet-root-ca.pem -noout -checkend 2592000 || echo "Certificate expires within 30 days!" | mail -s "KoreNet CA Expiration Warning" admin@korenet.cloud
```

## Production Readiness

### Status: ✅ PRODUCTION READY

- All components tested and validated
- Error handling implemented
- Rollback mechanisms in place
- Comprehensive logging enabled
- Cron automation configured
- Documentation complete

### Deployment Timeline

- **2025-10-12**: Initial rollout completed
- **Cron Schedule**: Every 6 hours (00:00, 06:00, 12:00, 18:00 UTC)
- **Next Scheduled Run**: Automatic based on cron schedule

## Support

For issues or questions:
- Review logs: `/var/log/korenet/`
- Check system status: `sudo systemctl status cron`
- Verify Docker services: `docker compose ps`
- Contact: KoreOps Security Automation Team

## Version History

- **2.0** (2025-10-12): Full production deployment with cron automation
- **1.0** (Initial): Manual execution prototype

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
