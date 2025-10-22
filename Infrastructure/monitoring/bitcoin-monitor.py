#!/usr/bin/env python3
"""
Bitcoin Node, Core, and Validator Monitoring System for KoreNet
Monitors Bitcoin infrastructure health, sync status, and validator operations
"""

import os
import sys
import json
import time
import requests
import base64
from datetime import datetime
from typing import Dict, List, Optional
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('bitcoin-monitor')

class BitcoinNodeMonitor:
    """Monitor Bitcoin Core nodes"""
    
    def __init__(self, node_url: str, rpc_user: str, rpc_password: str):
        self.node_url = node_url
        self.rpc_user = rpc_user
        self.rpc_password = rpc_password
        self.session = requests.Session()
        
        credentials = f"{rpc_user}:{rpc_password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        self.session.headers.update({
            'Authorization': f'Basic {encoded}',
            'Content-Type': 'application/json'
        })
    
    def rpc_call(self, method: str, params: List = None) -> Optional[Dict]:
        """Make RPC call to Bitcoin node"""
        if params is None:
            params = []
        
        payload = {
            'jsonrpc': '1.0',
            'id': 'bitcoin-monitor',
            'method': method,
            'params': params
        }
        
        try:
            response = self.session.post(self.node_url, json=payload, timeout=30)
            response.raise_for_status()
            result = response.json()
            
            if 'error' in result and result['error'] is not None:
                logger.error(f"RPC error for {method}: {result['error']}")
                return None
            
            return result.get('result')
        except Exception as e:
            logger.error(f"Failed to call {method}: {str(e)}")
            return None
    
    def get_blockchain_info(self) -> Optional[Dict]:
        """Get blockchain synchronization info"""
        return self.rpc_call('getblockchaininfo')
    
    def get_network_info(self) -> Optional[Dict]:
        """Get network information"""
        return self.rpc_call('getnetworkinfo')
    
    def get_peer_info(self) -> Optional[List]:
        """Get connected peers"""
        return self.rpc_call('getpeerinfo')
    
    def get_mempool_info(self) -> Optional[Dict]:
        """Get mempool information"""
        return self.rpc_call('getmempoolinfo')
    
    def get_wallet_info(self) -> Optional[Dict]:
        """Get wallet information"""
        return self.rpc_call('getwalletinfo')
    
    def get_mining_info(self) -> Optional[Dict]:
        """Get mining information"""
        return self.rpc_call('getmininginfo')
    
    def check_health(self) -> Dict:
        """Comprehensive health check"""
        health = {
            'timestamp': datetime.utcnow().isoformat(),
            'node_url': self.node_url,
            'status': 'unknown',
            'blockchain': {},
            'network': {},
            'peers': {},
            'mempool': {},
            'wallet': {},
            'issues': []
        }
        
        blockchain_info = self.get_blockchain_info()
        if blockchain_info:
            health['blockchain'] = {
                'chain': blockchain_info.get('chain'),
                'blocks': blockchain_info.get('blocks'),
                'headers': blockchain_info.get('headers'),
                'verification_progress': blockchain_info.get('verificationprogress', 0) * 100,
                'size_on_disk': blockchain_info.get('size_on_disk', 0) / (1024**3),  # GB
                'pruned': blockchain_info.get('pruned', False),
                'initial_block_download': blockchain_info.get('initialblockdownload', True)
            }
            
            if blockchain_info.get('initialblockdownload', True):
                health['issues'].append('Node is still in initial block download')
            
            blocks = blockchain_info.get('blocks', 0)
            headers = blockchain_info.get('headers', 0)
            if headers - blocks > 10:
                health['issues'].append(f'Node is behind by {headers - blocks} blocks')
        else:
            health['issues'].append('Failed to get blockchain info')
        
        network_info = self.get_network_info()
        if network_info:
            health['network'] = {
                'version': network_info.get('version'),
                'subversion': network_info.get('subversion'),
                'protocol_version': network_info.get('protocolversion'),
                'connections': network_info.get('connections'),
                'networks': network_info.get('networks', [])
            }
            
            if network_info.get('connections', 0) < 8:
                health['issues'].append(f"Low peer count: {network_info.get('connections', 0)}")
        else:
            health['issues'].append('Failed to get network info')
        
        peer_info = self.get_peer_info()
        if peer_info:
            health['peers'] = {
                'count': len(peer_info),
                'inbound': sum(1 for p in peer_info if p.get('inbound', False)),
                'outbound': sum(1 for p in peer_info if not p.get('inbound', False)),
                'peers': [
                    {
                        'addr': p.get('addr'),
                        'version': p.get('version'),
                        'subver': p.get('subver'),
                        'inbound': p.get('inbound'),
                        'synced_blocks': p.get('synced_blocks', 0),
                        'synced_headers': p.get('synced_headers', 0)
                    }
                    for p in peer_info[:10]  # Top 10 peers
                ]
            }
        
        mempool_info = self.get_mempool_info()
        if mempool_info:
            health['mempool'] = {
                'size': mempool_info.get('size'),
                'bytes': mempool_info.get('bytes'),
                'usage': mempool_info.get('usage'),
                'max_mempool': mempool_info.get('maxmempool'),
                'mempool_min_fee': mempool_info.get('mempoolminfee')
            }
            
            if mempool_info.get('size', 0) > 50000:
                health['issues'].append(f"Large mempool: {mempool_info.get('size')} transactions")
        
        wallet_info = self.get_wallet_info()
        if wallet_info:
            health['wallet'] = {
                'wallet_name': wallet_info.get('walletname'),
                'wallet_version': wallet_info.get('walletversion'),
                'balance': wallet_info.get('balance'),
                'unconfirmed_balance': wallet_info.get('unconfirmed_balance'),
                'immature_balance': wallet_info.get('immature_balance'),
                'txcount': wallet_info.get('txcount'),
                'keypoolsize': wallet_info.get('keypoolsize')
            }
        
        if len(health['issues']) == 0:
            health['status'] = 'healthy'
        elif len(health['issues']) <= 2:
            health['status'] = 'warning'
        else:
            health['status'] = 'critical'
        
        return health


class BitcoinValidatorMonitor:
    """Monitor Bitcoin validators in KoreChain"""
    
    def __init__(self, api_url: str, api_key: Optional[str] = None):
        self.api_url = api_url
        self.api_key = api_key
        self.session = requests.Session()
        
        if api_key:
            self.session.headers.update({
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            })
    
    def check_validator_health(self, validator_name: str) -> Dict:
        """Check health of a specific validator"""
        try:
            response = self.session.get(
                f"{self.api_url}/validators/{validator_name}/health",
                timeout=10
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to check {validator_name}: {str(e)}")
            return {
                'validator': validator_name,
                'status': 'error',
                'error': str(e)
            }
    
    def get_all_validators(self) -> List[str]:
        """Get list of all Bitcoin validators"""
        return [
            'bitcoin',
            'bitcoin-core',
            'bitcoin-cash',
            'bitcoin-sv',
            'bitcoin-gold',
            'bitcoin-private',
            'bitcoin-dark',
            'bitcoin-white',
            'bitcoin-lightning',
            'bitcoin-segwit',
            'bitcoin-interest',
            'bitcoin-plus',
            'bitcoin-atom',
            'bitcoin-z',
            'bitcoin-blue',
            'bitcoin-green',
            'bitcoin-red'
        ]
    
    def monitor_all_validators(self) -> Dict:
        """Monitor all Bitcoin validators"""
        results = {
            'timestamp': datetime.utcnow().isoformat(),
            'validators': {},
            'summary': {
                'total': 0,
                'healthy': 0,
                'warning': 0,
                'critical': 0,
                'error': 0
            }
        }
        
        validators = self.get_all_validators()
        results['summary']['total'] = len(validators)
        
        for validator in validators:
            health = self.check_validator_health(validator)
            results['validators'][validator] = health
            
            status = health.get('status', 'error')
            if status in results['summary']:
                results['summary'][status] += 1
        
        return results


class BitcoinMonitoringDashboard:
    """Main monitoring dashboard"""
    
    def __init__(self):
        self.node_monitors = []
        self.validator_monitor = None
        self.output_dir = '/home/ubuntu/repos/KoreNet/Infrastructure/monitoring/reports'
        os.makedirs(self.output_dir, exist_ok=True)
    
    def add_node(self, name: str, url: str, user: str, password: str):
        """Add a Bitcoin node to monitor"""
        monitor = BitcoinNodeMonitor(url, user, password)
        self.node_monitors.append({
            'name': name,
            'monitor': monitor
        })
    
    def set_validator_monitor(self, api_url: str, api_key: Optional[str] = None):
        """Set validator monitoring endpoint"""
        self.validator_monitor = BitcoinValidatorMonitor(api_url, api_key)
    
    def run_monitoring_cycle(self) -> Dict:
        """Run a complete monitoring cycle"""
        report = {
            'timestamp': datetime.utcnow().isoformat(),
            'nodes': {},
            'validators': {},
            'summary': {
                'nodes_total': len(self.node_monitors),
                'nodes_healthy': 0,
                'nodes_warning': 0,
                'nodes_critical': 0,
                'validators_total': 0,
                'validators_healthy': 0,
                'validators_warning': 0,
                'validators_critical': 0
            }
        }
        
        logger.info(f"Monitoring {len(self.node_monitors)} Bitcoin nodes...")
        for node_config in self.node_monitors:
            name = node_config['name']
            monitor = node_config['monitor']
            
            logger.info(f"Checking node: {name}")
            health = monitor.check_health()
            report['nodes'][name] = health
            
            status = health.get('status', 'unknown')
            if status == 'healthy':
                report['summary']['nodes_healthy'] += 1
            elif status == 'warning':
                report['summary']['nodes_warning'] += 1
            elif status == 'critical':
                report['summary']['nodes_critical'] += 1
        
        if self.validator_monitor:
            logger.info("Monitoring Bitcoin validators...")
            validator_results = self.validator_monitor.monitor_all_validators()
            report['validators'] = validator_results
            report['summary']['validators_total'] = validator_results['summary']['total']
            report['summary']['validators_healthy'] = validator_results['summary'].get('healthy', 0)
            report['summary']['validators_warning'] = validator_results['summary'].get('warning', 0)
            report['summary']['validators_critical'] = validator_results['summary'].get('critical', 0)
        
        return report
    
    def save_report(self, report: Dict):
        """Save monitoring report to file"""
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        filename = f"bitcoin_monitoring_{timestamp}.json"
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Report saved to: {filepath}")
        
        latest_path = os.path.join(self.output_dir, 'bitcoin_monitoring_latest.json')
        with open(latest_path, 'w') as f:
            json.dump(report, f, indent=2)
    
    def print_summary(self, report: Dict):
        """Print monitoring summary"""
        print("\n" + "="*80)
        print("BITCOIN INFRASTRUCTURE MONITORING REPORT")
        print("="*80)
        print(f"Timestamp: {report['timestamp']}")
        print()
        
        summary = report['summary']
        print("NODES SUMMARY:")
        print(f"  Total:    {summary['nodes_total']}")
        print(f"  Healthy:  {summary['nodes_healthy']}")
        print(f"  Warning:  {summary['nodes_warning']}")
        print(f"  Critical: {summary['nodes_critical']}")
        print()
        
        print("VALIDATORS SUMMARY:")
        print(f"  Total:    {summary['validators_total']}")
        print(f"  Healthy:  {summary['validators_healthy']}")
        print(f"  Warning:  {summary['validators_warning']}")
        print(f"  Critical: {summary['validators_critical']}")
        print()
        
        print("NODE DETAILS:")
        for name, node_data in report['nodes'].items():
            status = node_data.get('status', 'unknown').upper()
            blockchain = node_data.get('blockchain', {})
            network = node_data.get('network', {})
            
            print(f"\n  {name} [{status}]:")
            print(f"    Blocks: {blockchain.get('blocks', 'N/A')}")
            print(f"    Headers: {blockchain.get('headers', 'N/A')}")
            print(f"    Sync Progress: {blockchain.get('verification_progress', 0):.2f}%")
            print(f"    Connections: {network.get('connections', 'N/A')}")
            print(f"    Disk Size: {blockchain.get('size_on_disk', 0):.2f} GB")
            
            issues = node_data.get('issues', [])
            if issues:
                print(f"    Issues:")
                for issue in issues:
                    print(f"      - {issue}")
        
        print("\n" + "="*80)
    
    def run_continuous(self, interval: int = 300):
        """Run monitoring continuously"""
        logger.info(f"Starting continuous monitoring (interval: {interval}s)")
        
        try:
            while True:
                report = self.run_monitoring_cycle()
                self.save_report(report)
                self.print_summary(report)
                
                logger.info(f"Sleeping for {interval} seconds...")
                time.sleep(interval)
        except KeyboardInterrupt:
            logger.info("Monitoring stopped by user")


def main():
    """Main entry point"""
    dashboard = BitcoinMonitoringDashboard()
    
    bitcoin_rpc_user = os.getenv('BITCOIN_RPC_USERNAME', 'bryanadmin')
    bitcoin_rpc_password = os.getenv('BITCOIN_RPC_PASSWORD', 'S!exy123!@#')
    
    dashboard.add_node(
        name='bitcoin-core-production',
        url='http://bitcoin-core.blockchain.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-core-eastus',
        url='http://bitcoin-core-eastus.blockchain.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-core-southafrica',
        url='http://bitcoin-core-southafrica.blockchain.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-node-korenet-prod',
        url='http://bitcoin-node.korenet-prod.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-node-eastus',
        url='http://bitcoin-node-eastus.korenet-prod.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-node-southafrica',
        url='http://bitcoin-node-southafrica.korenet-prod.svc.cluster.local:8332',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    dashboard.add_node(
        name='bitcoin-core-external',
        url='https://bitcoin.korenet.cloud',
        user=bitcoin_rpc_user,
        password=bitcoin_rpc_password
    )
    
    jwt_token = os.getenv('JWT_BEARER')
    dashboard.set_validator_monitor(
        api_url='https://api.korenet.cloud/v1',
        api_key=jwt_token
    )
    
    if len(sys.argv) > 1 and sys.argv[1] == '--continuous':
        interval = int(sys.argv[2]) if len(sys.argv) > 2 else 300
        dashboard.run_continuous(interval)
    else:
        report = dashboard.run_monitoring_cycle()
        dashboard.save_report(report)
        dashboard.print_summary(report)


if __name__ == '__main__':
    main()
