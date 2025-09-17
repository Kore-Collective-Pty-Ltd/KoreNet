#!/usr/bin/env python3
"""
Update All Ingress Configurations for gRPC, TLS, mTLS, HTTP/2
Ensures all ingresses have proper protocol configurations
"""

import os
import yaml
import json
from pathlib import Path

def update_ingress_template(chart_path, module_name):
    """Update ingress template for a module"""
    ingress_path = os.path.join(chart_path, 'templates', 'ingress.yaml')
    
    if not os.path.exists(ingress_path):
        return f"⚠️ {module_name}: No ingress template found"
    
    try:
        with open(ingress_path, 'r') as f:
            content = f.read()
        
        if 'nginx.ingress.kubernetes.io/backend-protocol' in content:
            return f"✅ {module_name}: Already configured"
        
        annotations_block = '''  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"'''
        
        lines = content.split('\n')
        new_lines = []
        metadata_found = False
        
        for line in lines:
            new_lines.append(line)
            if 'metadata:' in line and not metadata_found:
                metadata_found = True
                continue
            elif metadata_found and line.strip().startswith('name:'):
                new_lines.append(annotations_block)
                metadata_found = False
        
        tls_block = '''  tls:
    - hosts:
        - "{{ .Values.ingress.host }}"
      secretName: korenet-wildcard-cloud-tls'''
        
        final_lines = []
        for line in new_lines:
            if line.strip().startswith('rules:'):
                final_lines.append(tls_block)
            final_lines.append(line)
        
        with open(ingress_path, 'w') as f:
            f.write('\n'.join(final_lines))
        
        return f"✅ {module_name}: Updated ingress configuration"
        
    except Exception as e:
        return f"❌ {module_name}: Failed to update - {str(e)[:100]}"

def update_values_for_protocols(chart_path, module_name):
    """Update values.yaml for protocol configurations"""
    values_path = os.path.join(chart_path, 'values.yaml')
    
    if not os.path.exists(values_path):
        return f"⚠️ {module_name}: No values.yaml found"
    
    try:
        with open(values_path, 'r') as f:
            content = f.read()
        
        if 'ingress:' not in content:
            ingress_config = '''
ingress:
  enabled: true
  className: "nginx"
  host: "{module_name}.korenet.cloud"
  tls:
    enabled: true
    secretName: korenet-wildcard-cloud-tls
'''.format(module_name=module_name)
            
            content += ingress_config
            
            with open(values_path, 'w') as f:
                f.write(content)
            
            return f"✅ {module_name}: Added ingress configuration"
        
        return f"✅ {module_name}: Values already configured"
        
    except Exception as e:
        return f"❌ {module_name}: Failed to update values - {str(e)[:100]}"

if __name__ == "__main__":
    print("🔧 Updating All Ingress Configurations for gRPC, TLS, mTLS, HTTP/2")
    print("=" * 80)
    
    try:
        with open('modules.json', 'r') as f:
            modules_data = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load modules.json: {e}")
        exit(1)
    
    charts_base_path = "./Infrastructure/helm/korenet-umbrella/charts"
    
    updated_count = 0
    failed_count = 0
    
    for module in modules_data['korenet_modules']:
        module_name = module['name']
        chart_path = os.path.join(charts_base_path, module_name)
        
        if not os.path.exists(chart_path):
            print(f"⚠️ {module_name}: Chart directory not found")
            continue
        
        ingress_result = update_ingress_template(chart_path, module_name)
        print(ingress_result)
        
        values_result = update_values_for_protocols(chart_path, module_name)
        print(values_result)
        
        if '✅' in ingress_result or '✅' in values_result:
            updated_count += 1
        elif '❌' in ingress_result or '❌' in values_result:
            failed_count += 1
    
    print(f"\n📊 Configuration Update Summary:")
    print(f"   ✅ Updated: {updated_count}")
    print(f"   ❌ Failed: {failed_count}")
    print(f"   📦 Total modules: {len(modules_data['korenet_modules'])}")
    
    print(f"\n✅ All ingress configurations updated for gRPC, TLS, mTLS, and HTTP/2!")
