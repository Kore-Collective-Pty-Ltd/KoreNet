const jwt = require('jsonwebtoken');

const JWT_SECRET = process.env.JWT_SECRET_KEY || 'KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade';
const JWT_ISSUER = process.env.JWT_ISSUER || 'korenet.cloud';
const JWT_AUDIENCE = process.env.JWT_AUDIENCE || 'api.korenet.cloud';

function generateSuperadminToken() {
  const payload = {
    sub: 'cryptohost-dashboard',
    name: 'CryptoHost Dashboard',
    roles: 'korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,superadmin',
    iss: JWT_ISSUER,
    aud: JWT_AUDIENCE,
    iat: Math.floor(Date.now() / 1000),
    exp: Math.floor(Date.now() / 1000) + (24 * 60 * 60) // 24 hours
  };

  return jwt.sign(payload, JWT_SECRET, { algorithm: 'HS256' });
}

function getBearerToken() {
  return `Bearer ${generateSuperadminToken()}`;
}

module.exports = {
  generateSuperadminToken,
  getBearerToken,
  JWT_SECRET,
  JWT_ISSUER,
  JWT_AUDIENCE
};
