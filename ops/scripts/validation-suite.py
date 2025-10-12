#!/usr/bin/env python3
"""
KoreNet AutoHeal Validation Suite
Version: 2.0
Author: KoreOps Security Automation Team

Comprehensive validation framework for certificates, APIs, and system health.
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import socket
import ssl


class ValidationResult:
    """Represents a validation test result"""
    def __init__(self, name: str, passed: bool, message: str, severity: str = "info"):
        self.name = name
        self.passed = passed
        self.message = message
        self.severity = severity  # info, warning, critical
        self.timestamp = datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "passed": self.passed,
            "message": self.message,
            "severity": self.severity,
            "timestamp": self.timestamp
        }


class CertificateValidationTests:
    """Certificate validation test suite"""
    
    @staticmethod
    def test_korenet_root_ca_installed() -> ValidationResult:
        """Test if KoreNet Root CA is installed"""
        ca_paths = [
            "/etc/ssl/certs/korenet-root-ca.pem",
            "/usr/local/share/ca-certificates/korenet-root-ca.crt"
        ]
        
        for path in ca_paths:
            if Path(path).exists():
                return ValidationResult(
                    "KoreNet Root CA Installation",
                    True,
                    f"Root CA found at {path}",
                    "info"
                )
        
        return ValidationResult(
            "KoreNet Root CA Installation",
            False,
            "Root CA not found in expected locations",
            "critical"
        )
    
    @staticmethod
    def test_certificate_validity() -> ValidationResult:
        """Test validity of all certificates"""
        cert_paths = ["/etc/ssl/certs", "/usr/local/share/ca-certificates"]
        invalid_certs = []
        
        for cert_dir in cert_paths:
            cert_path = Path(cert_dir)
            if not cert_path.exists():
                continue
            
            for cert_file in cert_path.rglob("*.pem"):
                try:
                    result = subprocess.run(
                        ["openssl", "x509", "-in", str(cert_file), "-noout"],
                        capture_output=True,
                        timeout=5
                    )
                    if result.returncode != 0:
                        invalid_certs.append(str(cert_file))
                except:
                    invalid_certs.append(str(cert_file))
        
        if invalid_certs:
            return ValidationResult(
                "Certificate Validity Check",
                False,
                f"Found {len(invalid_certs)} invalid certificates",
                "warning"
            )
        
        return ValidationResult(
            "Certificate Validity Check",
            True,
            "All certificates are valid",
            "info"
        )
    
    @staticmethod
    def test_certificate_expiry() -> ValidationResult:
        """Test for expiring certificates"""
        expiring_certs = []
        warning_days = 30
        
        cert_paths = ["/etc/ssl/certs"]
        for cert_dir in cert_paths:
            cert_path = Path(cert_dir)
            if not cert_path.exists():
                continue
            
            for cert_file in cert_path.rglob("*.pem"):
                try:
                    result = subprocess.run(
                        ["openssl", "x509", "-in", str(cert_file), "-noout", "-enddate"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if result.returncode == 0:
                        date_str = result.stdout.split("=")[1].strip()
                        expiry = datetime.strptime(date_str, "%b %d %H:%M:%S %Y %Z")
                        days_remaining = (expiry - datetime.utcnow()).days
                        
                        if days_remaining < warning_days:
                            expiring_certs.append((str(cert_file), days_remaining))
                except:
                    pass
        
        if expiring_certs:
            messages = [f"{cert}: {days} days" for cert, days in expiring_certs]
            return ValidationResult(
                "Certificate Expiry Check",
                False,
                f"Found {len(expiring_certs)} certificates expiring within {warning_days} days: {', '.join(messages[:3])}",
                "warning"
            )
        
        return ValidationResult(
            "Certificate Expiry Check",
            True,
            f"No certificates expiring within {warning_days} days",
            "info"
        )


class SystemHealthTests:
    """System health validation test suite"""
    
    @staticmethod
    def test_disk_space() -> ValidationResult:
        """Test available disk space"""
        try:
            result = subprocess.run(
                ["df", "-h", "/var/log"],
                capture_output=True,
                text=True
            )
            lines = result.stdout.strip().split("\n")
            if len(lines) > 1:
                parts = lines[1].split()
                usage = int(parts[4].strip('%'))
                
                if usage > 90:
                    return ValidationResult(
                        "Disk Space Check",
                        False,
                        f"Disk usage at {usage}% - critically high",
                        "critical"
                    )
                elif usage > 80:
                    return ValidationResult(
                        "Disk Space Check",
                        True,
                        f"Disk usage at {usage}% - consider cleanup",
                        "warning"
                    )
                else:
                    return ValidationResult(
                        "Disk Space Check",
                        True,
                        f"Disk usage at {usage}% - healthy",
                        "info"
                    )
        except Exception as e:
            return ValidationResult(
                "Disk Space Check",
                False,
                f"Failed to check disk space: {e}",
                "warning"
            )
    
    @staticmethod
    def test_cron_service() -> ValidationResult:
        """Test if cron service is running"""
        try:
            result = subprocess.run(
                ["systemctl", "is-active", "cron"],
                capture_output=True,
                text=True
            )
            if result.stdout.strip() == "active":
                return ValidationResult(
                    "Cron Service Status",
                    True,
                    "Cron service is active and running",
                    "info"
                )
            else:
                return ValidationResult(
                    "Cron Service Status",
                    False,
                    f"Cron service status: {result.stdout.strip()}",
                    "critical"
                )
        except Exception as e:
            return ValidationResult(
                "Cron Service Status",
                False,
                f"Failed to check cron service: {e}",
                "critical"
            )
    
    @staticmethod
    def test_docker_service() -> ValidationResult:
        """Test if Docker service is running"""
        try:
            result = subprocess.run(
                ["docker", "ps"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                container_count = len(result.stdout.strip().split("\n")) - 1
                return ValidationResult(
                    "Docker Service Status",
                    True,
                    f"Docker is running with {container_count} containers",
                    "info"
                )
            else:
                return ValidationResult(
                    "Docker Service Status",
                    False,
                    "Docker service not responding",
                    "critical"
                )
        except Exception as e:
            return ValidationResult(
                "Docker Service Status",
                False,
                f"Docker check failed: {e}",
                "critical"
            )
    
    @staticmethod
    def test_log_directory() -> ValidationResult:
        """Test if log directory is writable"""
        log_dir = Path("/var/log/korenet")
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            test_file = log_dir / ".write_test"
            test_file.write_text("test")
            test_file.unlink()
            return ValidationResult(
                "Log Directory Access",
                True,
                "Log directory is writable",
                "info"
            )
        except Exception as e:
            return ValidationResult(
                "Log Directory Access",
                False,
                f"Log directory not writable: {e}",
                "critical"
            )


class APIHealthTests:
    """API health validation test suite"""
    
    @staticmethod
    def test_localhost_api() -> ValidationResult:
        """Test localhost API accessibility"""
        try:
            import requests
            response = requests.get("http://localhost:8080/health", timeout=5)
            if response.status_code == 200:
                return ValidationResult(
                    "Localhost API Health",
                    True,
                    "Localhost API responding normally",
                    "info"
                )
            else:
                return ValidationResult(
                    "Localhost API Health",
                    False,
                    f"API returned status {response.status_code}",
                    "warning"
                )
        except Exception as e:
            return ValidationResult(
                "Localhost API Health",
                False,
                f"API not accessible: {str(e)[:100]}",
                "warning"
            )


class ValidationSuite:
    """Main validation suite orchestrator"""
    
    def __init__(self):
        self.results: List[ValidationResult] = []
    
    def run_all_tests(self):
        """Run all validation tests"""
        print("🧪 Running KoreNet AutoHeal Validation Suite")
        print("=" * 80)
        
        print("\n📋 Certificate Validation Tests")
        self.run_test(CertificateValidationTests.test_korenet_root_ca_installed)
        self.run_test(CertificateValidationTests.test_certificate_validity)
        self.run_test(CertificateValidationTests.test_certificate_expiry)
        
        print("\n💻 System Health Tests")
        self.run_test(SystemHealthTests.test_disk_space)
        self.run_test(SystemHealthTests.test_cron_service)
        self.run_test(SystemHealthTests.test_docker_service)
        self.run_test(SystemHealthTests.test_log_directory)
        
        print("\n🌐 API Health Tests")
        self.run_test(APIHealthTests.test_localhost_api)
        
        print("\n" + "=" * 80)
        self.print_summary()
        
        return self.all_critical_passed()
    
    def run_test(self, test_func):
        """Run a single test and record result"""
        try:
            result = test_func()
            self.results.append(result)
            
            emoji = "✅" if result.passed else "❌"
            severity_indicator = {
                "info": "ℹ️",
                "warning": "⚠️",
                "critical": "🔴"
            }
            
            print(f"  {emoji} {result.name}")
            print(f"     {severity_indicator[result.severity]} {result.message}")
            
        except Exception as e:
            result = ValidationResult(
                test_func.__name__,
                False,
                f"Test execution failed: {e}",
                "critical"
            )
            self.results.append(result)
            print(f"  ❌ {result.name}")
            print(f"     🔴 {result.message}")
    
    def print_summary(self):
        """Print validation summary"""
        total = len(self.results)
        passed = len([r for r in self.results if r.passed])
        failed = total - passed
        
        critical_failures = [r for r in self.results if not r.passed and r.severity == "critical"]
        warnings = [r for r in self.results if not r.passed and r.severity == "warning"]
        
        print("📊 Validation Summary")
        print(f"  Total Tests: {total}")
        print(f"  Passed: {passed}")
        print(f"  Failed: {failed}")
        print(f"  Critical Failures: {len(critical_failures)}")
        print(f"  Warnings: {len(warnings)}")
        
        if critical_failures:
            print("\n🔴 Critical Issues:")
            for result in critical_failures:
                print(f"  - {result.name}: {result.message}")
        
        if warnings:
            print("\n⚠️  Warnings:")
            for result in warnings:
                print(f"  - {result.name}: {result.message}")
    
    def all_critical_passed(self) -> bool:
        """Check if all critical tests passed"""
        critical_failures = [r for r in self.results if not r.passed and r.severity == "critical"]
        return len(critical_failures) == 0
    
    def export_results(self, output_file: Path):
        """Export results to JSON file"""
        output = {
            "timestamp": datetime.utcnow().isoformat(),
            "total_tests": len(self.results),
            "passed": len([r for r in self.results if r.passed]),
            "failed": len([r for r in self.results if not r.passed]),
            "critical_failures": len([r for r in self.results if not r.passed and r.severity == "critical"]),
            "results": [r.to_dict() for r in self.results]
        }
        
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2)
        
        print(f"\n💾 Results exported to: {output_file}")


def main():
    """Main entry point"""
    suite = ValidationSuite()
    success = suite.run_all_tests()
    
    output_file = Path("/var/log/korenet/validation-results.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    suite.export_results(output_file)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
