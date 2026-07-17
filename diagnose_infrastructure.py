#!/usr/bin/env python3
"""Diagnose KoreNet Infrastructure Connectivity Issues"""

import requests
import socket
import dns.resolver
from requests.exceptions import RequestException

def check_dns(hostname):
    """Check DNS resolution"""
    print(f"\n{'='*80}")
    print(f"DNS Check: {hostname}")
    print(f"{'='*80}")
    
    try:
        answers = dns.resolver.resolve(hostname, 'A')
        for rdata in answers:
            print(f"✅ DNS A Record: {rdata.address}")
        return True
    except dns.resolver.NXDOMAIN:
        print(f"❌ DNS NXDOMAIN: {hostname} does not exist")
        return False
    except dns.resolver.NoAnswer:
        print(f"❌ DNS NoAnswer: {hostname} has no A records")
        return False
    except Exception as e:
        print(f"❌ DNS Error: {e}")
        return False

def check_tcp_connection(hostname, port=443):
    """Check TCP connection"""
    print(f"\nTCP Connection Check: {hostname}:{port}")
    
    try:
        sock = socket.create_connection((hostname, port), timeout=10)
        sock.close()
        print(f"✅ TCP connection successful")
        return True
    except socket.timeout:
        print(f"❌ TCP connection timeout")
        return False
    except socket.gaierror as e:
        print(f"❌ DNS resolution failed: {e}")
        return False
    except Exception as e:
        print(f"❌ TCP connection failed: {e}")
        return False

def check_https_endpoint(url):
    """Check HTTPS endpoint"""
    print(f"\nHTTPS Endpoint Check: {url}")
    
    try:
        response = requests.get(url, timeout=10, verify=True)
        print(f"✅ Status Code: {response.status_code}")
        print(f"✅ Response Time: {response.elapsed.total_seconds():.2f}s")
        
        if response.headers:
            print(f"Server: {response.headers.get('Server', 'N/A')}")
            print(f"Content-Type: {response.headers.get('Content-Type', 'N/A')}")
        
        return response.status_code
    except requests.exceptions.SSLError as e:
        print(f"❌ SSL Error: {e}")
        return None
    except RequestException as e:
        print(f"❌ Request Error: {e}")
        return None

def main():
    """Main diagnostic function"""
    print("="*80)
    print("KORENET INFRASTRUCTURE DIAGNOSTICS")
    print("="*80)
    
    endpoints = [
        ("api.korenet.cloud", "https://api.korenet.cloud"),
        ("treasury.korenet.cloud", "https://treasury.korenet.cloud"),
        ("swift.korenet.cloud", "https://swift.korenet.cloud"),
    ]
    
    results = {}
    
    for hostname, url in endpoints:
        print(f"\n{'#'*80}")
        print(f"Diagnosing: {hostname}")
        print(f"{'#'*80}")
        
        dns_ok = check_dns(hostname)
        tcp_ok = check_tcp_connection(hostname) if dns_ok else False
        https_status = check_https_endpoint(url) if tcp_ok else None
        
        results[hostname] = {
            'dns': dns_ok,
            'tcp': tcp_ok,
            'https_status': https_status
        }
    
    print(f"\n{'='*80}")
    print("DIAGNOSTIC SUMMARY")
    print(f"{'='*80}")
    
    for hostname, result in results.items():
        print(f"\n{hostname}:")
        print(f"  DNS: {'✅' if result['dns'] else '❌'}")
        print(f"  TCP: {'✅' if result['tcp'] else '❌'}")
        print(f"  HTTPS: {result['https_status'] if result['https_status'] else '❌'}")
    
    print(f"\n{'='*80}")
    print("RECOMMENDATIONS")
    print(f"{'='*80}")
    
    for hostname, result in results.items():
        if not result['dns']:
            print(f"\n❌ {hostname}: DNS not configured")
            print(f"   → Add DNS A record pointing to Azure Load Balancer IP")
        elif not result['tcp']:
            print(f"\n❌ {hostname}: TCP connection failed")
            print(f"   → Check Azure NSG rules and Load Balancer configuration")
        elif result['https_status'] == 404:
            print(f"\n⚠️ {hostname}: Endpoint returns 404")
            print(f"   → Service is running but endpoints may not be configured")
            print(f"   → Check ingress controller and service routing")
        elif result['https_status'] and result['https_status'] >= 500:
            print(f"\n❌ {hostname}: Server error {result['https_status']}")
            print(f"   → Check application logs and service health")
        elif result['https_status'] and result['https_status'] < 400:
            print(f"\n✅ {hostname}: Working correctly")

if __name__ == "__main__":
    main()
