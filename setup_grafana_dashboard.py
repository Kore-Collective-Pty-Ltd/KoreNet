#!/usr/bin/env python3
"""
KoreNet Grafana Dashboard Setup and Test Script
Test and configure Grafana dashboard for KoreNet Ledger Watcher v7.7.7
"""

import json
import requests
import os
from datetime import datetime

class GrafanaDashboardManager:
    def __init__(self, grafana_url="http://grafana.internal", api_key=None):
        self.grafana_url = grafana_url.rstrip('/')
        self.api_key = api_key or os.getenv('GRAFANA_API_KEY')
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
    def test_connectivity(self):
        """Test connectivity to Grafana instance"""
        try:
            response = requests.get(f"{self.grafana_url}/api/health", 
                                  headers=self.headers, timeout=10)
            if response.status_code == 200:
                print("✅ Grafana connectivity: OK")
                return True
            else:
                print(f"⚠️ Grafana responded with: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Grafana connectivity failed: {e}")
            return False
    
    def test_metrics_endpoint(self, ledger_watcher_url="http://localhost:9100"):
        """Test if ledger watcher metrics are available"""
        try:
            response = requests.get(f"{ledger_watcher_url}/metrics", timeout=10)
            if response.status_code == 200:
                metrics_text = response.text
                expected_metrics = [
                    'korenet_tx_discovered_total',
                    'korenet_tx_posted_total', 
                    'korenet_pending_tx_count',
                    'korenet_active_workers',
                    'korenet_api_response_time_seconds'
                ]
                
                missing_metrics = []
                for metric in expected_metrics:
                    if metric not in metrics_text:
                        missing_metrics.append(metric)
                
                if not missing_metrics:
                    print("✅ All expected metrics are available")
                    return True
                else:
                    print(f"⚠️ Missing metrics: {missing_metrics}")
                    return False
            else:
                print(f"❌ Metrics endpoint returned: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Metrics endpoint test failed: {e}")
            return False
    
    def load_dashboard_config(self, dashboard_file="grafana-dashboard-ledger-watcher.json"):
        """Load dashboard configuration from file"""
        try:
            with open(dashboard_file, 'r') as f:
                dashboard_config = json.load(f)
            print(f"✅ Dashboard config loaded from {dashboard_file}")
            return dashboard_config
        except Exception as e:
            print(f"❌ Failed to load dashboard config: {e}")
            return None
    
    def import_dashboard(self, dashboard_config):
        """Import dashboard to Grafana"""
        if not self.test_connectivity():
            return False
            
        try:
            response = requests.post(f"{self.grafana_url}/api/dashboards/db",
                                   headers=self.headers,
                                   json=dashboard_config,
                                   timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Dashboard imported successfully!")
                print(f"📊 Dashboard URL: {self.grafana_url}/d/{result.get('uid')}")
                return True
            else:
                print(f"❌ Dashboard import failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Dashboard import error: {e}")
            return False
    
    def generate_test_report(self):
        """Generate a test report for dashboard setup"""
        print("🔍 KoreNet Grafana Dashboard Test Report")
        print("=" * 60)
        print(f"⏰ Timestamp: {datetime.now()}")
        print(f"🎯 Grafana URL: {self.grafana_url}")
        
        # Test metrics
        metrics_ok = self.test_metrics_endpoint()
        
        # Test dashboard config
        dashboard_config = self.load_dashboard_config()
        config_ok = dashboard_config is not None
        
        # Test Grafana connectivity
        grafana_ok = self.test_connectivity()
        
        print("\n📊 Test Results:")
        print(f"{'✅' if metrics_ok else '❌'} Ledger Watcher Metrics")
        print(f"{'✅' if config_ok else '❌'} Dashboard Configuration")
        print(f"{'✅' if grafana_ok else '❌'} Grafana Connectivity")
        
        if all([metrics_ok, config_ok, grafana_ok]):
            print("\n🚀 Ready to import dashboard!")
            if input("Import dashboard now? (y/N): ").lower() == 'y':
                self.import_dashboard(dashboard_config)
        else:
            print("\n⚠️ Prerequisites not met. Please check the failed items above.")
        
        return all([metrics_ok, config_ok, grafana_ok])

def main():
    """Main execution function"""
    print("🚀 KoreNet Grafana Dashboard Manager")
    print("=" * 50)
    
    # Try different Grafana endpoints
    grafana_endpoints = [
        "http://grafana.internal",
        "http://localhost:3000",
        "https://korenet-grafana.grafana.azure.com"
    ]
    
    api_key = input("Enter Grafana API Key (or press Enter to use GRAFANA_API_KEY env var): ").strip()
    if not api_key:
        api_key = os.getenv('GRAFANA_API_KEY')
    
    if not api_key:
        print("⚠️ No API key provided. Some features may not work.")
    
    for endpoint in grafana_endpoints:
        print(f"\n📡 Testing endpoint: {endpoint}")
        manager = GrafanaDashboardManager(endpoint, api_key)
        
        if manager.test_connectivity():
            print(f"✅ Using Grafana endpoint: {endpoint}")
            manager.generate_test_report()
            break
    else:
        print("\n❌ No accessible Grafana endpoints found.")
        print("🔧 Running metrics-only test...")
        manager = GrafanaDashboardManager()
        manager.test_metrics_endpoint()
        manager.load_dashboard_config()

if __name__ == "__main__":
    main()