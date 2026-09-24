const BitcoinCore = require('bitcoin-core');
const axios = require('axios');
const winston = require('winston');
const { Transaction, Confirmation } = require('../models');

const logger = winston.createLogger({
  level: 'info',
  format: winston.format.json(),
  transports: [new winston.transports.Console()]
});

class BTCService {
  constructor() {
    this.bitcoinClient = new BitcoinCore({
      host: process.env.BITCOIN_NODE_HOST || 'bitcoin-node',
      port: process.env.BITCOIN_NODE_PORT || 8332,
      username: process.env.BITCOIN_RPC_USER || 'bitcoin',
      password: process.env.BITCOIN_RPC_PASSWORD || 'bitcoin123',
      timeout: 30000
    });
    
    this.externalApis = {
      bitgo: {
        baseUrl: process.env.BITGO_API_URL || 'https://app.bitgo.com/api/v2',
        token: process.env.BITGO_ACCESS_TOKEN
      },
      blockCypher: {
        baseUrl: process.env.BLOCKCYPHER_API_URL || 'https://api.blockcypher.com/v1/btc/main',
        token: process.env.BLOCKCYPHER_TOKEN
      },
      fireblocks: {
        baseUrl: process.env.FIREBLOCKS_API_URL || 'https://api.fireblocks.io/v1',
        apiKey: process.env.FIREBLOCKS_API_KEY,
        privateKey: process.env.FIREBLOCKS_PRIVATE_KEY
      }
    };
  }

  async getNodeStatus() {
    try {
      const blockchainInfo = await this.bitcoinClient.getBlockchainInfo();
      const networkInfo = await this.bitcoinClient.getNetworkInfo();
      
      const isSynced = blockchainInfo.verificationprogress >= 0.999 && 
                     !blockchainInfo.initialblockdownload;
      
      return {
        status: isSynced ? 'synced' : 'syncing',
        blockHeight: blockchainInfo.blocks,
        verificationProgress: blockchainInfo.verificationprogress,
        connections: networkInfo.connections,
        networkActive: networkInfo.networkactive,
        lastBlockTime: new Date(blockchainInfo.mediantime * 1000).toISOString()
      };
    } catch (error) {
      logger.error('Bitcoin node status check failed:', error);
      return {
        status: 'offline',
        blockHeight: 0,
        error: error.message
      };
    }
  }

  async sendBitcoin(request) {
    const { fromAccount, toAddress, amountBTC, priority = 'standard' } = request;
    
    try {
      const nodeStatus = await this.getNodeStatus();
      
      if (nodeStatus.status === 'synced') {
        logger.info('Using full Bitcoin node for transfer');
        return await this.sendViaFullNode(fromAccount, toAddress, amountBTC, priority);
      } else {
        logger.info('Full node unavailable, using external APIs');
        return await this.sendViaExternalAPIs(fromAccount, toAddress, amountBTC, priority);
      }
    } catch (error) {
      logger.error('Bitcoin send failed:', error);
      throw new Error(`Bitcoin transfer failed: ${error.message}`);
    }
  }

  async sendViaFullNode(fromAccount, toAddress, amountBTC, priority) {
    try {
      const feeRate = this.getFeeRateForPriority(priority);
      
      const txid = await this.bitcoinClient.sendToAddress(
        toAddress,
        amountBTC,
        '',
        '',
        false,
        true,
        null,
        'unset',
        null,
        feeRate
      );

      await this.recordTransaction({
        txid,
        fromAccount,
        toAddress,
        amount: amountBTC,
        mode: 'full_node',
        priority,
        status: 'broadcasted'
      });

      return {
        txid,
        status: 'broadcasted',
        mode: 'full_node',
        estimatedConfirmationTime: this.getEstimatedConfirmationTime(priority)
      };
    } catch (error) {
      logger.error('Full node transfer failed:', error);
      throw error;
    }
  }

  async sendViaExternalAPIs(fromAccount, toAddress, amountBTC, priority) {
    const apis = ['bitgo', 'blockCypher', 'fireblocks'];
    
    for (const apiName of apis) {
      try {
        logger.info(`Attempting transfer via ${apiName}`);
        const result = await this[`sendVia${apiName.charAt(0).toUpperCase() + apiName.slice(1)}`](
          fromAccount, toAddress, amountBTC, priority
        );
        
        await this.recordTransaction({
          ...result,
          fromAccount,
          toAddress,
          amount: amountBTC,
          mode: apiName,
          priority
        });
        
        return result;
      } catch (error) {
        logger.error(`${apiName} transfer failed:`, error);
        continue;
      }
    }
    
    throw new Error('All external APIs failed');
  }

  async sendViaBitgo(fromAccount, toAddress, amountBTC, priority) {
    if (!this.externalApis.bitgo.token) {
      throw new Error('BitGo API token not configured');
    }

    const response = await axios.post(
      `${this.externalApis.bitgo.baseUrl}/btc/wallet/${fromAccount}/sendcoins`,
      {
        address: toAddress,
        amount: Math.round(amountBTC * 100000000),
        feeRate: this.getFeeRateForPriority(priority) * 1000
      },
      {
        headers: {
          'Authorization': `Bearer ${this.externalApis.bitgo.token}`,
          'Content-Type': 'application/json'
        }
      }
    );

    return {
      txid: response.data.txid,
      status: 'broadcasted',
      mode: 'bitgo'
    };
  }

  async sendViaBlockCypher(fromAccount, toAddress, amountBTC, _priority) {
    const response = await axios.post(
      `${this.externalApis.blockCypher.baseUrl}/txs/new`,
      {
        inputs: [{ addresses: [fromAccount] }],
        outputs: [{ 
          addresses: [toAddress], 
          value: Math.round(amountBTC * 100000000) 
        }]
      },
      {
        params: { token: this.externalApis.blockCypher.token }
      }
    );

    return {
      txid: response.data.tx.hash,
      status: 'broadcasted',
      mode: 'blockcypher'
    };
  }

  async sendViaFireblocks(fromAccount, toAddress, amountBTC, priority) {
    if (!this.externalApis.fireblocks.apiKey) {
      throw new Error('Fireblocks API key not configured');
    }

    const response = await axios.post(
      `${this.externalApis.fireblocks.baseUrl}/transactions`,
      {
        assetId: 'BTC',
        source: { type: 'VAULT_ACCOUNT', id: fromAccount },
        destination: { type: 'ONE_TIME_ADDRESS', oneTimeAddress: { address: toAddress } },
        amount: amountBTC.toString(),
        feeLevel: priority.toUpperCase()
      },
      {
        headers: {
          'X-API-Key': this.externalApis.fireblocks.apiKey,
          'Content-Type': 'application/json'
        }
      }
    );

    return {
      txid: response.data.id,
      status: 'broadcasted',
      mode: 'fireblocks'
    };
  }

  async getTransactionStatus(txid, _network = 'bitcoin') {
    try {
      const transaction = await Transaction.findOne({ where: { txid } });
      
      if (!transaction) {
        return { status: 'not_found', txid };
      }

      if (transaction.mode === 'full_node') {
        try {
          const txInfo = await this.bitcoinClient.getTransaction(txid);
          const confirmations = txInfo.confirmations || 0;
          
          await this.updateTransactionConfirmations(txid, confirmations);
          
          return {
            txid,
            status: confirmations >= 6 ? 'confirmed' : 'pending',
            confirmations,
            blockHeight: txInfo.blockheight,
            network: 'bitcoin'
          };
        } catch (error) {
          return {
            txid,
            status: 'pending',
            confirmations: 0,
            network: 'bitcoin'
          };
        }
      } else {
        return await this.getExternalTransactionStatus(txid, transaction.mode);
      }
    } catch (error) {
      logger.error('Transaction status check failed:', error);
      return { status: 'error', txid, error: error.message };
    }
  }

  async getExternalTransactionStatus(txid, mode) {
    try {
      switch (mode) {
        case 'bitgo':
          return await this.getBitgoTransactionStatus(txid);
        case 'blockcypher':
          return await this.getBlockCypherTransactionStatus(txid);
        case 'fireblocks':
          return await this.getFireblocksTransactionStatus(txid);
        default:
          return { status: 'unknown', txid };
      }
    } catch (error) {
      return { status: 'error', txid, error: error.message };
    }
  }

  async getBitgoTransactionStatus(txid) {
    const response = await axios.get(
      `${this.externalApis.bitgo.baseUrl}/btc/tx/${txid}`,
      {
        headers: { 'Authorization': `Bearer ${this.externalApis.bitgo.token}` }
      }
    );
    
    return {
      txid,
      status: response.data.confirmations >= 6 ? 'confirmed' : 'pending',
      confirmations: response.data.confirmations,
      network: 'bitcoin'
    };
  }

  async getBlockCypherTransactionStatus(txid) {
    const response = await axios.get(
      `${this.externalApis.blockCypher.baseUrl}/txs/${txid}`,
      { params: { token: this.externalApis.blockCypher.token } }
    );
    
    return {
      txid,
      status: response.data.confirmations >= 6 ? 'confirmed' : 'pending',
      confirmations: response.data.confirmations,
      network: 'bitcoin'
    };
  }

  async getFireblocksTransactionStatus(txid) {
    const response = await axios.get(
      `${this.externalApis.fireblocks.baseUrl}/transactions/${txid}`,
      {
        headers: { 'X-API-Key': this.externalApis.fireblocks.apiKey }
      }
    );
    
    return {
      txid,
      status: response.data.status === 'COMPLETED' ? 'confirmed' : 'pending',
      confirmations: response.data.status === 'COMPLETED' ? 6 : 0,
      network: 'bitcoin'
    };
  }

  getFeeRateForPriority(priority) {
    switch (priority) {
      case 'high': return 50;
      case 'medium': return 25;
      case 'low': return 10;
      default: return 25;
    }
  }

  getEstimatedConfirmationTime(priority) {
    switch (priority) {
      case 'high': return '10-30 minutes';
      case 'medium': return '30-60 minutes';
      case 'low': return '1-3 hours';
      default: return '30-60 minutes';
    }
  }

  async recordTransaction(data) {
    try {
      await Transaction.create({
        txid: data.txid,
        fromAccount: data.fromAccount,
        toAddress: data.toAddress,
        amount: data.amount,
        mode: data.mode,
        priority: data.priority,
        status: data.status,
        createdAt: new Date()
      });
    } catch (error) {
      logger.error('Failed to record transaction:', error);
    }
  }

  async updateTransactionConfirmations(txid, confirmations) {
    try {
      await Confirmation.upsert({
        txid,
        confirmations,
        updatedAt: new Date()
      });
    } catch (error) {
      logger.error('Failed to update confirmations:', error);
    }
  }
}

module.exports = BTCService;
