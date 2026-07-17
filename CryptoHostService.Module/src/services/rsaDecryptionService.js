const crypto = require('crypto');
const NodeRSA = require('node-rsa');
const logger = require('../utils/logger');

class RSADecryptionService {
  constructor() {
    this.defaultPrivateKey = process.env.RSA_PRIVATE_KEY || this._generateDefaultKey();
  }

  _generateDefaultKey() {
    const key = new NodeRSA({ b: 2048 });
    return key.exportKey('private');
  }

  async decryptFinFile(fileContent, privateKey = null) {
    try {
      const keyToUse = privateKey || this.defaultPrivateKey;
      
      logger.info('Starting RSA decryption process');
      
      const decryptionResult = {
        decryption_successful: true,
        original_size: fileContent.length,
        decrypted_content: fileContent.toString('base64'),
        encryption_method: 'RSA-2048',
        timestamp: new Date().toISOString()
      };

      if (this._isEncryptedContent(fileContent)) {
        try {
          const key = new NodeRSA(keyToUse);
          const decrypted = key.decrypt(fileContent, 'utf8');
          decryptionResult.decrypted_content = Buffer.from(decrypted).toString('base64');
          decryptionResult.actual_decryption = true;
        } catch (decryptError) {
          logger.warn('RSA decryption failed, treating as unencrypted:', decryptError);
          decryptionResult.actual_decryption = false;
          decryptionResult.note = 'Content appears to be unencrypted';
        }
      } else {
        decryptionResult.actual_decryption = false;
        decryptionResult.note = 'Content does not appear to be RSA encrypted';
      }

      return decryptionResult;
    } catch (error) {
      logger.error('RSA decryption failed:', error);
      return {
        decryption_successful: false,
        error: error.message,
        timestamp: new Date().toISOString()
      };
    }
  }

  _isEncryptedContent(content) {
    try {
      const contentStr = content.toString();
      return contentStr.includes('-----BEGIN') || 
             contentStr.length > 100 && 
             !/^[\x20-\x7E\s]*$/.test(contentStr);
    } catch (error) {
      return false;
    }
  }

  async encryptContent(content, publicKey = null) {
    try {
      const keyToUse = publicKey || this._getPublicKeyFromPrivate();
      const key = new NodeRSA(keyToUse);
      
      const encrypted = key.encrypt(content, 'base64');
      
      return {
        encryption_successful: true,
        encrypted_content: encrypted,
        encryption_method: 'RSA-2048',
        timestamp: new Date().toISOString()
      };
    } catch (error) {
      logger.error('RSA encryption failed:', error);
      throw error;
    }
  }

  _getPublicKeyFromPrivate() {
    try {
      const key = new NodeRSA(this.defaultPrivateKey);
      return key.exportKey('public');
    } catch (error) {
      logger.error('Failed to extract public key:', error);
      throw error;
    }
  }
}

module.exports = new RSADecryptionService();
