const crypto = require('crypto');
const logger = require('../utils/logger');
const { verifyTokenSync } = require('../utils/jwtHelper');

class CryptoHostAuth {
  constructor() {
    this.superadminPrincipals = new Set(
      (process.env.AUTH_SUPERADMIN_EMAILS || 'bryan@korenet.cloud')
        .split(',')
        .map(principal => principal.trim().toLowerCase())
        .filter(Boolean)
    );
    this.superadminPasswordSalt = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_SALT || null;
    this.validTokens = (process.env.CRYPTOHOST_SUPERADMIN_TOKENS || '')
      .split(',')
      .map(token => token.trim())
      .filter(Boolean);
    this.superadminPasswordHash = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_HASH || null;
    this.operatorIdentities = new Set(
      (process.env.CRYPTOHOST_OPERATOR_IDENTITIES || '')
        .split(',')
        .map(identity => identity.trim().toLowerCase())
        .filter(Boolean)
    );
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

  _getAuthorizedPrincipal(claims) {
    return [claims.email, claims.preferred_username, claims.upn, claims.sub]
      .filter(value => typeof value === 'string' && value.trim())
      .map(value => value.trim().toLowerCase())
      .find(principal => this._isAuthorizedPrincipal(principal)) || null;
  }

  _hasSuperadminRole(claims) {
    const roles = Array.isArray(claims.roles)
      ? claims.roles
      : String(claims.roles || '').split(',');
    return roles.some(role => role.trim().toLowerCase() === 'superadmin');
  }

  _isAuthorizedPrincipal(principal) {
    return Boolean(principal && this.superadminPrincipals.has(principal));
  }

  async authenticateSuperadmin(req, email = null, password = null) {
    try {
      if (email && password) {
        const principal = email.trim().toLowerCase();
        if (this._isAuthorizedPrincipal(principal) && this._verifyPassword(password)) {
          logger.info(`CryptoHost password authentication successful for ${principal}`);
          return { principal, authMethod: 'password_auth' };
        } else {
          logger.warn(`CryptoHost password authentication failed for ${email}`);
          throw new Error('Invalid email or password');
        }
      }

      const authHeader = req.headers.authorization;
      if (authHeader && authHeader.startsWith('Bearer ')) {
        const token = authHeader.split(' ')[1];
        if (this.validTokens.includes(token)) {
          logger.warn('Legacy CryptoHost token authentication rejected because it has no attributable principal');
          throw new Error('Principal-bound authorization required');
        }

        const verification = verifyTokenSync(token);
        if (verification.valid) {
          const principal = this._getAuthorizedPrincipal(verification.decoded);
          if (principal && this._hasSuperadminRole(verification.decoded)) {
            logger.info(`CryptoHost JWT authentication successful for ${principal}`);
            return { principal, authMethod: 'jwt_bearer_auth' };
          }
          throw new Error('Principal is not authorized as CryptoHost superadmin');
        }
      }

      throw new Error('Missing or invalid authorization');
    } catch (error) {
      logger.error('CryptoHost authentication failed:', error);
      throw error;
    }
  }

  async getCurrentOperator(req) {
    const authHeader = req.headers.authorization;
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      throw new Error('Operator authentication required');
    }
    const verification = verifyTokenSync(authHeader.slice(7));
    if (!verification.valid || !verification.decoded) {
      throw new Error('Operator authentication required');
    }
    const claims = verification.decoded;
    const roles = (Array.isArray(claims.roles) ? claims.roles : String(claims.roles || '').split(','))
      .filter(role => typeof role === 'string')
      .map(role => role.trim().toLowerCase());
    const tenantId = typeof claims.tid === 'string' ? claims.tid.toLowerCase() : '';
    const objectId = typeof claims.oid === 'string' ? claims.oid.toLowerCase() : '';
    const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
    if (!uuid.test(tenantId) || !uuid.test(objectId)
      || !this.operatorIdentities.has(`${tenantId}:${objectId}`)
      || !roles.some(role => ['operator', 'operations', 'cryptohost.operator'].includes(role))) {
      throw new Error('Principal is not authorized as CryptoHost operator');
    }
    return {
      tenantId,
      objectId,
      role: 'operator',
      authenticated_via: 'jwt_bearer_auth'
    };
  }

  async getCurrentUser(req, email = null, password = null) {
    const authentication = await this.authenticateSuperadmin(req, email, password);
    if (authentication) {
      return {
        email: authentication.principal,
        role: 'superadmin',
        authenticated_via: authentication.authMethod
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
  requireCryptohostAuth,
  requireCryptohostOperator: async (req, res, next) => {
    try {
      req.user = await cryptohostAuth.getCurrentOperator(req);
      next();
    } catch (error) {
      logger.warn('CryptoHost operator authentication rejected');
      res.status(401).json({ error: 'Operator authentication required' });
    }
  }
};
