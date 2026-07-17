const crypto = require('crypto');
const logger = require('../utils/logger');
const { verifyTokenSync } = require('../utils/jwtHelper');

class CryptoHostAuth {
  constructor() {
    this.superadminEmail = 'bryan@korenet.cloud';
    this.superadminPasswordSalt = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_SALT || null;
    this.validTokens = (process.env.CRYPTOHOST_SUPERADMIN_TOKENS || '')
      .split(',')
      .map(token => token.trim())
      .filter(Boolean);
    this.superadminPasswordHash = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_HASH || null;
  }

  _hasConfiguredPasswordAuth() {
    return Boolean(this.superadminPasswordHash && this.superadminPasswordSalt);
  }

  _verifyPassword(password) {
    try {
      if (!this._hasConfiguredPasswordAuth()) {
        logger.warn('CryptoHost password authentication is not configured');
        return false;
      }

      const salt = this.superadminPasswordSalt;
      const iterations = 100000;
      const keyLength = 32;
      const digest = 'sha256';
      
      const key = crypto.pbkdf2Sync(password, salt, iterations, keyLength, digest);
      return key.toString('base64') === this.superadminPasswordHash;
    } catch (error) {
      logger.error('Password verification failed:', error);
      return false;
    }
  }

  async authenticateSuperadmin(req, email = null, password = null) {
    try {
      if (email && password) {
        if (email === this.superadminEmail && this._verifyPassword(password)) {
          logger.info(`CryptoHost password authentication successful for ${this.superadminEmail}`);
          return true;
        } else {
          logger.warn(`CryptoHost password authentication failed for ${email}`);
          throw new Error('Invalid email or password');
        }
      }

      const authHeader = req.headers.authorization;
      if (authHeader && authHeader.startsWith('Bearer ')) {
        const token = authHeader.split(' ')[1];
        if (this.validTokens.includes(token)) {
          logger.info(`CryptoHost superadmin authentication successful for ${this.superadminEmail}`);
          return true;
        }

        const verification = verifyTokenSync(token);
        if (verification.valid) {
          logger.info(`CryptoHost JWT authentication successful for ${this.superadminEmail}`);
          return true;
        }
      }

      throw new Error('Missing or invalid authorization');
    } catch (error) {
      logger.error('CryptoHost authentication failed:', error);
      throw error;
    }
  }

  async getCurrentUser(req, email = null, password = null) {
    if (await this.authenticateSuperadmin(req, email, password)) {
      const authMethod = email && password ? 'password_auth' : 'cryptohost_bearer_auth';
      return {
        email: this.superadminEmail,
        role: 'superadmin',
        authenticated_via: authMethod
      };
    }
    throw new Error('Authentication required');
  }
}

const cryptohostAuth = new CryptoHostAuth();

const requireCryptohostAuth = async (req, res, next) => {
  try {
    const user = await cryptohostAuth.getCurrentUser(req);
    req.user = user;
    next();
  } catch (error) {
    res.status(401).json({ error: error.message });
  }
};

module.exports = {
  cryptohostAuth,
  requireCryptohostAuth
};
