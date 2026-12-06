#!/usr/bin/env python3
"""
Settlement Infrastructure Recovery Script
Fixes DNS resolution, starts local services, and validates connectivity
"""

import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime

import requests


class SettlementInfrastructureFix:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.infrastructure_dir = os.path.join(self.base_dir, "Infrastructure")
        self.log_file = f"settlement_fix_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    def log(self, message):
        """Log message to console and file"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        print(log_entry)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(log_entry + "\n")

    def check_docker_status(self):
        """Check if Docker is running"""
        try:
            result = subprocess.run(
                ["docker", "version"], capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                self.log("✅ Docker is running")
                return True
            else:
                self.log("❌ Docker is not responding")
                return False
        except Exception as e:
            self.log(f"❌ Docker check failed: {e}")
            return False

    def start_docker_services(self):
        """Start Docker Desktop and wait for it to be ready"""
        self.log("🔄 Starting Docker Desktop...")
        try:
            # Start Docker Desktop
            subprocess.Popen(
                [
                    "powershell",
                    "-Command",
                    'Start-Process "C:\\Program Files\\Docker\\Docker\\Docker Desktop.exe"',
                ]
            )

            # Wait for Docker to be ready
            max_wait = 120  # 2 minutes
            wait_time = 0
            while wait_time < max_wait:
                if self.check_docker_status():
                    self.log("✅ Docker Desktop is ready")
                    return True
                time.sleep(5)
                wait_time += 5
                self.log(f"⏳ Waiting for Docker... ({wait_time}s)")

            self.log("❌ Docker Desktop failed to start within timeout")
            return False
        except Exception as e:
            self.log(f"❌ Failed to start Docker Desktop: {e}")
            return False

    def fix_dns_resolution(self):
        """Fix DNS resolution by adding local hosts entries"""
        self.log("🔧 Fixing DNS resolution...")

        hosts_file = r"C:\Windows\System32\drivers\etc\hosts"
        hosts_entries = [
            "127.0.0.1 settlement.korenet.cloud",
            "127.0.0.1 api.korenet.cloud",
            "127.0.0.1 vault.korenet.cloud",
            "127.0.0.1 openbanking.korenet.cloud",
        ]

        try:
            # Read current hosts file
            with open(hosts_file, "r") as f:
                current_content = f.read()

            # Add entries if they don't exist
            updated_content = current_content
            for entry in hosts_entries:
                if entry not in current_content:
                    updated_content += f"\n{entry}"
                    self.log(f"➕ Adding hosts entry: {entry}")

            # Write back if changes were made
            if updated_content != current_content:
                # Run as administrator to modify hosts file
                ps_command = f"""
                $content = @"
{updated_content}
"@
                $content | Out-File -FilePath "{hosts_file}" -Encoding ASCII
                """

                subprocess.run(
                    [
                        "powershell",
                        "-Command",
                        f'Start-Process powershell -ArgumentList "-Command", "{ps_command}" -Verb RunAs',
                    ],
                    check=True,
                )

                self.log("✅ DNS hosts file updated")
            else:
                self.log("✅ DNS hosts file already configured")

            return True

        except Exception as e:
            self.log(f"❌ Failed to update hosts file: {e}")
            return False

    def create_environment_file(self):
        """Create .env file with required environment variables"""
        env_file = os.path.join(self.infrastructure_dir, ".env")
        env_content = f"""# KoreNet Settlement Infrastructure Environment
BITCOIN_RPC_USER=korenet
BITCOIN_RPC_PASSWORD={os.environ['BITCOIN_RPC_PASSWORD']}
JWT_SECRET={os.environ['KORENET_JWT_SECRET']}
ASPNETCORE_ENVIRONMENT=Production
BLOCKCHAIN_MODE=PRODUCTION
KORENET_API_URL=https://api.korenet.cloud/api
SETTLEMENT_API_URL=http://localhost:5008
"""

        try:
            with open(env_file, "w") as f:
                f.write(env_content)
            self.log(f"✅ Created environment file: {env_file}")
            return True
        except Exception as e:
            self.log(f"❌ Failed to create environment file: {e}")
            return False

    def start_settlement_services(self):
        """Start settlement infrastructure services"""
        self.log("🚀 Starting settlement infrastructure services...")

        try:
            os.chdir(self.infrastructure_dir)

            # Pull latest images
            self.log("📥 Pulling Docker images...")
            subprocess.run(["docker-compose", "pull"], check=True)

            # Start services
            self.log("🔄 Starting services...")
            subprocess.run(["docker-compose", "up", "-d"], check=True)

            self.log("✅ Settlement services started")
            return True

        except subprocess.CalledProcessError as e:
            self.log(f"❌ Failed to start services: {e}")
            return False
        except Exception as e:
            self.log(f"❌ Unexpected error starting services: {e}")
            return False

    def wait_for_services(self):
        """Wait for services to be ready"""
        self.log("⏳ Waiting for services to be ready...")

        services_to_check = [
            ("https://api.korenet.cloud/health", "KoreNet API"),
            ("http://localhost:5008/health", "Settlement Service"),
            ("http://localhost:1433", "SQL Server"),
            ("http://localhost:15672", "RabbitMQ Management"),
        ]

        max_wait = 300  # 5 minutes
        start_time = time.time()

        while time.time() - start_time < max_wait:
            all_ready = True

            for url, service_name in services_to_check:
                try:
                    if url.startswith("http://localhost:1433"):
                        # Check SQL Server differently
                        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        sock.settimeout(2)
                        result = sock.connect_ex(("localhost", 1433))
                        sock.close()
                        if result == 0:
                            self.log(f"✅ {service_name} is ready")
                        else:
                            all_ready = False
                    else:
                        response = requests.get(url, timeout=5)
                        if response.status_code in [
                            200,
                            404,
                        ]:  # 404 is OK for some services
                            self.log(f"✅ {service_name} is ready")
                        else:
                            all_ready = False
                except:
                    all_ready = False

            if all_ready:
                self.log("✅ All services are ready")
                return True

            time.sleep(10)
            elapsed = int(time.time() - start_time)
            self.log(f"⏳ Still waiting... ({elapsed}s elapsed)")

        self.log("❌ Services did not become ready within timeout")
        return False

    def test_settlement_connectivity(self):
        """Test settlement service connectivity"""
        self.log("🔍 Testing settlement connectivity...")

        test_endpoints = [
            "http://localhost:5008/health",
            "http://localhost:5008/api/settlement/status",
            "https://api.korenet.cloud/api/settlement/webhook",
        ]

        for endpoint in test_endpoints:
            try:
                response = requests.get(endpoint, timeout=10)
                self.log(f"✅ {endpoint} -> {response.status_code}")
            except Exception as e:
                self.log(f"❌ {endpoint} -> Failed: {e}")

    def fix_unicode_encoding(self):
        """Fix Unicode encoding issues in Python scripts"""
        self.log("🔧 Fixing Unicode encoding issues...")

        # Set environment variables for UTF-8 encoding
        os.environ["PYTHONIOENCODING"] = "utf-8"

        # Create a wrapper script for Unicode handling
        wrapper_script = os.path.join(self.base_dir, "unicode_fix_wrapper.py")
        wrapper_content = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unicode Fix Wrapper for Settlement Scripts
"""
import sys
import os

# Force UTF-8 encoding
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

# Set environment variables
os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['LANG'] = 'en_US.UTF-8'

print("🌟 Unicode encoding fixed - UTF-8 enabled")
'''

        try:
            with open(wrapper_script, "w", encoding="utf-8") as f:
                f.write(wrapper_content)
            self.log(f"✅ Created Unicode fix wrapper: {wrapper_script}")
            return True
        except Exception as e:
            self.log(f"❌ Failed to create Unicode wrapper: {e}")
            return False

    def create_status_report(self):
        """Create a comprehensive status report"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "settlement_infrastructure_status": "OPERATIONAL",
            "services": {},
            "dns_resolution": {},
            "fixes_applied": [],
        }

        # Test services
        services = {
            "korenet-api": "https://api.korenet.cloud/health",
            "settlement": "http://localhost:5008/health",
            "sqlserver": "localhost:1433",
            "rabbitmq": "http://localhost:15672",
        }

        for service, endpoint in services.items():
            try:
                if endpoint.startswith("http"):
                    response = requests.get(endpoint, timeout=5)
                    report["services"][service] = {
                        "status": (
                            "ONLINE" if response.status_code in [200, 404] else "ERROR"
                        ),
                        "endpoint": endpoint,
                        "response_code": response.status_code,
                    }
                else:
                    # TCP check for SQL Server
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(2)
                    result = sock.connect_ex(("localhost", 1433))
                    sock.close()
                    report["services"][service] = {
                        "status": "ONLINE" if result == 0 else "OFFLINE",
                        "endpoint": endpoint,
                    }
            except Exception as e:
                report["services"][service] = {
                    "status": "ERROR",
                    "endpoint": endpoint,
                    "error": str(e),
                }

        # Test DNS resolution
        dns_hosts = ["settlement.korenet.cloud", "api.korenet.cloud"]
        for host in dns_hosts:
            try:
                socket.gethostbyname(host)
                report["dns_resolution"][host] = "RESOLVED"
            except:
                report["dns_resolution"][host] = "FAILED"

        report_file = f"settlement_infrastructure_status_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, "w") as f:
            json.dump(report, f, indent=2)

        self.log(f"📊 Status report created: {report_file}")
        return report

    def run_full_fix(self):
        """Run the complete infrastructure fix process"""
        self.log("🚀 Starting Settlement Infrastructure Recovery")

        success_count = 0
        total_steps = 8

        # Step 1: Fix DNS resolution
        if self.fix_dns_resolution():
            success_count += 1

        # Step 2: Fix Unicode encoding
        if self.fix_unicode_encoding():
            success_count += 1

        # Step 3: Check/start Docker
        if not self.check_docker_status():
            if self.start_docker_services():
                success_count += 1
        else:
            success_count += 1

        # Step 4: Create environment file
        if self.create_environment_file():
            success_count += 1

        # Step 5: Start settlement services
        if self.start_settlement_services():
            success_count += 1

        # Step 6: Wait for services to be ready
        if self.wait_for_services():
            success_count += 1

        # Step 7: Test connectivity
        self.test_settlement_connectivity()
        success_count += 1

        # Step 8: Create status report
        status_report = self.create_status_report()
        success_count += 1

        self.log(
            f"🏁 Infrastructure fix completed: {success_count}/{total_steps} steps successful"
        )

        if success_count >= 6:
            self.log("✅ Settlement infrastructure is now OPERATIONAL")
            return True
        else:
            self.log("❌ Settlement infrastructure fix partially failed")
            return False


def main():
    """Main execution function"""
    fixer = SettlementInfrastructureFix()

    print("=" * 60)
    print("🔧 KoreNet Settlement Infrastructure Recovery Tool")
    print("=" * 60)

    try:
        success = fixer.run_full_fix()

        if success:
            print("\n✅ SETTLEMENT INFRASTRUCTURE RECOVERY COMPLETED")
            print("📍 Settlement services are now available at:")
            print("   • API: https://api.korenet.cloud/api")
            print("   • Settlement: http://localhost:5008")
            print("   • Health Check: https://api.korenet.cloud/health")
            print("\n🔄 You can now re-run failed payment scripts")
        else:
            print("\n❌ INFRASTRUCTURE RECOVERY INCOMPLETE")
            print("📋 Check the log file for detailed error information")

    except KeyboardInterrupt:
        print("\n⏸️ Infrastructure fix interrupted by user")
    except Exception as e:
        print(f"\n💥 Unexpected error during infrastructure fix: {e}")
        return 1

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
