const express = require('express');
const cors = require('cors');
const jwt = require('jsonwebtoken');
const bcrypt = require('bcryptjs');
const fs = require('fs');
const path = require('path');
const archiver = require('archiver');
const rateLimit = require('express-rate-limit');
const { createPublicKey } = require('crypto');
const { v4: uuidv4 } = require('uuid');

const app = express();
const PORT = process.env.PORT || 3001;

const JWT_SECRET = process.env.JWT_SECRET;
if (!JWT_SECRET) {
  console.error('FATAL: JWT_SECRET environment variable is required');
  console.error('Please set JWT_SECRET before starting the server');
  process.exit(1);
}

const FRONTEND_ORIGIN = process.env.FRONTEND_ORIGIN || 'http://localhost:3000';
const M365_TENANT_ID = process.env.M365_TENANT_ID || 'common';
const M365_CLIENT_ID = process.env.M365_CLIENT_ID;
const M365_ALLOWED_DOMAIN = process.env.M365_ALLOWED_DOMAIN;
const M365_SUPERADMINS = (process.env.M365_SUPERADMINS || '')
  .split(',')
  .map((value) => value.trim().toLowerCase())
  .filter(Boolean);
const OMEGA_ULTRA_MODE = (process.env.OMEGA_ULTRA_MODE || 'enabled').toLowerCase() !== 'disabled';
const OMEGA_ULTRA_VARIANT = process.env.OMEGA_ULTRA_VARIANT || 'omega_ultra_prime_infinity';

const VALID_PACK_IDS = ['sarb', 'capitec', 'standard-bank', 'fnb', 'nedbank', 'absa', 'investec'];

app.use(cors({
  origin: FRONTEND_ORIGIN,
  methods: ['GET', 'POST'],
  credentials: false,
}));
app.use(express.json());
app.disable('x-powered-by');

const authLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 5, // Limit each IP to 5 requests per windowMs
  message: 'Too many authentication attempts, please try again later',
  standardHeaders: true,
  legacyHeaders: false,
});

const downloadLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 20, // Limit each IP to 20 downloads per windowMs
  message: 'Too many download requests, please try again later',
  standardHeaders: true,
  legacyHeaders: false,
});

const users = [];
const withdrawalRequests = [];
const applicationRequests = [];
const escalationRequests = [];

let microsoftOpenIdCache = null;
let microsoftOpenIdFetchedAt = 0;
let microsoftJwksCache = null;
let microsoftJwksFetchedAt = 0;

if (process.env.ALLOW_DEMO_USERS === 'true') {
  console.warn('WARNING: Demo users are enabled. This should only be used for development.');
  
  const adminPasswordHash = process.env.ADMIN_PASSWORD_HASH;
  const capitecPasswordHash = process.env.CAPITEC_PASSWORD_HASH;
  
  if (!adminPasswordHash || !capitecPasswordHash) {
    console.error('FATAL: When ALLOW_DEMO_USERS=true, both ADMIN_PASSWORD_HASH and CAPITEC_PASSWORD_HASH must be set');
    console.error('Generate bcrypt hashes with: node -e "console.log(require(\'bcryptjs\').hashSync(\'your-password\', 12))"');
    process.exit(1);
  }
  
  users.push(
    {
      id: 1,
      email: 'admin@korenet.cloud',
      password: adminPasswordHash,
      role: 'superadmin',
      bank: null,
    },
    {
      id: 2,
      email: 'capitec@korenet.cloud',
      password: capitecPasswordHash,
      role: 'bank_user',
      bank: 'capitec',
    }
  );
} else {
  console.log('Demo users disabled. Set ALLOW_DEMO_USERS=true to enable for development.');
}

const authenticateToken = (req, res, next) => {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1];

  if (!token) {
    return res.status(401).json({ message: 'Access token required' });
  }

  jwt.verify(token, JWT_SECRET, { algorithms: ['HS256'] }, (err, user) => {
    if (err) {
      return res.status(403).json({ message: 'Invalid or expired token' });
    }
    req.user = user;
    next();
  });
};

const decodeJwtSegment = (segment) => {
  const base64 = segment.replace(/-/g, '+').replace(/_/g, '/');
  const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
  return JSON.parse(Buffer.from(padded, 'base64').toString('utf8'));
};

const getMicrosoftOpenIdConfiguration = async () => {
  const now = Date.now();
  if (microsoftOpenIdCache && now - microsoftOpenIdFetchedAt < 60 * 60 * 1000) {
    return microsoftOpenIdCache;
  }

  const openIdUrl = `https://login.microsoftonline.com/${M365_TENANT_ID}/v2.0/.well-known/openid-configuration`;
  const response = await fetch(openIdUrl);
  if (!response.ok) {
    throw new Error('Unable to fetch Microsoft OpenID configuration');
  }

  microsoftOpenIdCache = await response.json();
  microsoftOpenIdFetchedAt = now;
  return microsoftOpenIdCache;
};

const getMicrosoftJwks = async () => {
  const now = Date.now();
  if (microsoftJwksCache && now - microsoftJwksFetchedAt < 60 * 60 * 1000) {
    return microsoftJwksCache;
  }

  const openIdConfig = await getMicrosoftOpenIdConfiguration();
  const response = await fetch(openIdConfig.jwks_uri);
  if (!response.ok) {
    throw new Error('Unable to fetch Microsoft JWKS');
  }

  microsoftJwksCache = await response.json();
  microsoftJwksFetchedAt = now;
  return microsoftJwksCache;
};

const verifyMicrosoftIdToken = async (idToken) => {
  if (!M365_CLIENT_ID) {
    throw new Error('M365_CLIENT_ID is not configured on the backend');
  }

  const tokenParts = idToken.split('.');
  if (tokenParts.length !== 3) {
    throw new Error('Malformed id_token');
  }

  const header = decodeJwtSegment(tokenParts[0]);
  if (!header || header.alg !== 'RS256' || !header.kid) {
    throw new Error('Unsupported id_token signing algorithm');
  }

  const jwks = await getMicrosoftJwks();
  const signingKey = (jwks.keys || []).find((key) => key.kid === header.kid);
  if (!signingKey || !Array.isArray(signingKey.x5c) || signingKey.x5c.length === 0) {
    throw new Error('Unable to find matching signing key for id_token');
  }

  const cert = `-----BEGIN CERTIFICATE-----\n${signingKey.x5c[0]}\n-----END CERTIFICATE-----`;
  const publicKey = createPublicKey(cert);

  const issuer = `https://login.microsoftonline.com/${M365_TENANT_ID}/v2.0`;

  const payload = await new Promise((resolve, reject) => {
    jwt.verify(
      idToken,
      publicKey,
      {
        algorithms: ['RS256'],
        issuer,
        audience: M365_CLIENT_ID,
      },
      (err, decoded) => {
        if (err) {
          reject(err);
          return;
        }
        resolve(decoded);
      }
    );
  });

  return payload;
};

const requireSuperAdmin = (req, res, next) => {
  if (req.user.role !== 'superadmin') {
    return res.status(403).json({ message: 'Superadmin access required' });
  }
  next();
};

const summarizeStatuses = (records, statusSelector = (record) => record.status) => {
  const byStatus = records.reduce((accumulator, record) => {
    const key = statusSelector(record) || 'unknown';
    accumulator[key] = (accumulator[key] || 0) + 1;
    return accumulator;
  }, {});

  return {
    total: records.length,
    byStatus,
  };
};

const getOmegaUltraProfile = () => ({
  mode: OMEGA_ULTRA_MODE ? 'enabled' : 'disabled',
  variant: OMEGA_ULTRA_VARIANT,
  sovereign: true,
  capabilities: [
    'escalation_intake',
    'monitoring_enrichment',
    'm365_domain_guardrail',
    'lick_omega_ultra_variant',
  ],
  guardrail: 'No payment or settlement execution is performed by this service',
});

app.post('/api/auth/login', authLimiter, async (req, res) => {
  const { email, password } = req.body;

  const user = users.find((u) => u.email === email);
  if (!user) {
    return res.status(401).json({ message: 'Invalid credentials' });
  }

  const validPassword = await bcrypt.compare(password, user.password);
  if (!validPassword) {
    return res.status(401).json({ message: 'Invalid credentials' });
  }

  const token = jwt.sign(
    {
      id: user.id,
      email: user.email,
      role: user.role,
      bank: user.bank,
    },
    JWT_SECRET,
    { algorithm: 'HS256', expiresIn: '24h' }
  );

  res.json({
    token,
    user: {
      id: user.id,
      email: user.email,
      role: user.role,
      bank: user.bank,
    },
  });
});

app.post('/api/auth/m365', authLimiter, async (req, res) => {
  try {
    const { idToken } = req.body;

    if (!idToken) {
      return res.status(400).json({ message: 'idToken is required' });
    }

    const microsoftPayload = await verifyMicrosoftIdToken(idToken);
    const email = (microsoftPayload.preferred_username || microsoftPayload.email || '').toLowerCase();

    if (!email) {
      return res.status(400).json({ message: 'Unable to resolve user email from Microsoft token' });
    }

    if (M365_ALLOWED_DOMAIN) {
      const validDomain = email.endsWith(`@${M365_ALLOWED_DOMAIN.toLowerCase()}`);
      if (!validDomain) {
        return res.status(403).json({ message: 'Your Microsoft 365 account is not allowed for this portal' });
      }
    }

    const isSuperAdmin = M365_SUPERADMINS.includes(email);
    const role = isSuperAdmin ? 'superadmin' : 'bank_user';

    const token = jwt.sign(
      {
        id: microsoftPayload.oid || microsoftPayload.sub,
        email,
        role,
        bank: null,
        authProvider: 'm365',
      },
      JWT_SECRET,
      { algorithm: 'HS256', expiresIn: '24h' }
    );

    res.json({
      token,
      user: {
        id: microsoftPayload.oid || microsoftPayload.sub,
        email,
        role,
        bank: null,
        authProvider: 'm365',
      },
    });
  } catch (error) {
    return res.status(401).json({ message: `Microsoft authentication failed: ${error.message}` });
  }
});

app.get('/api/auth/profile', authLimiter, authenticateToken, (req, res) => {
  const user = users.find((u) => u.id === req.user.id);
  if (!user) {
    return res.status(404).json({ message: 'User not found' });
  }

  res.json({
    user: {
      id: user.id,
      email: user.email,
      role: user.role,
      bank: user.bank,
    },
  });
});

app.get('/api/welcome-packs/:packId/download', downloadLimiter, authenticateToken, async (req, res) => {
  const { packId } = req.params;
  
  if (!VALID_PACK_IDS.includes(packId)) {
    return res.status(400).json({ message: 'Invalid welcome pack ID' });
  }
  
  if (req.user.role !== 'superadmin' && req.user.bank !== packId && packId !== 'sarb') {
    return res.status(403).json({ message: 'Access denied to this welcome pack' });
  }

  const baseDir = path.resolve(__dirname, '../../welcome-packs');
  const packPath = path.join(baseDir, packId);
  
  if (!packPath.startsWith(baseDir)) {
    return res.status(400).json({ message: 'Invalid path' });
  }
  
  if (!fs.existsSync(packPath)) {
    return res.status(404).json({ message: 'Welcome pack not found' });
  }

  const archive = archiver('zip', {
    zlib: { level: 9 }
  });

  res.attachment(`korenet-${packId}-welcome-pack-v7.7.7.zip`);
  archive.pipe(res);

  archive.directory(packPath, false);
  archive.finalize();
});

app.get('/api/admin/users', authenticateToken, requireSuperAdmin, (req, res) => {
  const userList = users.map((u) => ({
    id: u.id,
    email: u.email,
    role: u.role,
    bank: u.bank,
    status: 'active',
    lastLogin: 'N/A',
  }));

  res.json({ users: userList });
});

app.get('/api/admin/stats', authenticateToken, requireSuperAdmin, (req, res) => {
  res.json({
    stats: {
      totalUsers: users.length,
      totalDownloads: 0,
      welcomePacks: 7,
      totalDragonCrownApplications: applicationRequests.length,
      totalDragonCrownRequests: withdrawalRequests.length,
    },
  });
});

app.post('/api/dragon-crown/applications', authenticateToken, (req, res) => {
  const { applicationType, institution, requestedAmountUsdt, note } = req.body;

  if (!applicationType || typeof applicationType !== 'string' || !applicationType.trim()) {
    return res.status(400).json({ message: 'applicationType is required' });
  }

  if (!institution || typeof institution !== 'string' || !institution.trim()) {
    return res.status(400).json({ message: 'institution is required' });
  }

  if (!requestedAmountUsdt || Number(requestedAmountUsdt) <= 0) {
    return res.status(400).json({ message: 'requestedAmountUsdt must be a positive number' });
  }

  const applicationRecord = {
    applicationId: `DCA-${uuidv4()}`,
    createdAtUtc: new Date().toISOString(),
    requestedBy: req.user.email,
    applicationType: applicationType.trim(),
    institution: institution.trim(),
    requestedAmountUsdt: Number(requestedAmountUsdt),
    note: typeof note === 'string' ? note.trim() : null,
    status: 'submitted_pending_review',
    sovereignStackGuardrail: 'No payment/settlement execution performed by this endpoint',
  };

  applicationRequests.unshift(applicationRecord);

  return res.status(201).json({
    message: 'Dragon Crown application submitted',
    application: applicationRecord,
  });
});

app.get('/api/dragon-crown/applications/mine', authenticateToken, (req, res) => {
  const records = applicationRequests.filter((entry) => {
    if (req.user.role === 'superadmin') {
      return true;
    }
    return entry.requestedBy === req.user.email;
  });

  return res.json({ applications: records });
});

app.post('/api/dragon-crown/withdrawals', authenticateToken, (req, res) => {
  const { amountUsdt, destinationAddress, network, approvalReference, note } = req.body;

  if (!amountUsdt || Number(amountUsdt) <= 0) {
    return res.status(400).json({ message: 'amountUsdt must be a positive number' });
  }

  if (!destinationAddress || typeof destinationAddress !== 'string' || destinationAddress.trim().length < 10) {
    return res.status(400).json({ message: 'destinationAddress is required and appears invalid' });
  }

  if (!network || typeof network !== 'string') {
    return res.status(400).json({ message: 'network is required' });
  }

  const approvalValue = (approvalReference || '').trim();
  const initialStatus = approvalValue.toUpperCase().startsWith('APP-')
    ? 'approved_ready_for_runbook'
    : 'submitted_pending_approval_validation';

  const requestRecord = {
    requestId: `DCW-${uuidv4()}`,
    createdAtUtc: new Date().toISOString(),
    requestedBy: req.user.email,
    amountUsdt: Number(amountUsdt),
    destinationAddress: destinationAddress.trim(),
    network: network.trim().toUpperCase(),
    approvalReference: approvalValue || null,
    note: typeof note === 'string' ? note.trim() : null,
    status: initialStatus,
    sovereignStackGuardrail: 'No payment/settlement execution performed by this endpoint',
  };

  withdrawalRequests.unshift(requestRecord);

  return res.status(201).json({
    message: 'Dragon Crown withdrawal request submitted',
    request: requestRecord,
  });
});

app.get('/api/dragon-crown/withdrawals/mine', authenticateToken, (req, res) => {
  const records = withdrawalRequests.filter((entry) => {
    if (req.user.role === 'superadmin') {
      return true;
    }
    return entry.requestedBy === req.user.email;
  });

  return res.json({ requests: records });
});

app.post('/api/dragon-crown/escalations', authenticateToken, (req, res) => {
  const { referenceType, referenceId, severity, reason } = req.body;

  const normalizedReferenceType = typeof referenceType === 'string' ? referenceType.trim().toLowerCase() : '';
  if (!normalizedReferenceType || !['application', 'withdrawal', 'general'].includes(normalizedReferenceType)) {
    return res.status(400).json({ message: 'referenceType must be one of: application, withdrawal, general' });
  }

  const normalizedSeverity = typeof severity === 'string' ? severity.trim().toUpperCase() : '';
  if (!normalizedSeverity || !['L1', 'L2', 'L3', 'L4'].includes(normalizedSeverity)) {
    return res.status(400).json({ message: 'severity must be one of: L1, L2, L3, L4' });
  }

  const normalizedReason = typeof reason === 'string' ? reason.trim() : '';
  if (!normalizedReason) {
    return res.status(400).json({ message: 'reason is required' });
  }

  const normalizedReferenceId = typeof referenceId === 'string' ? referenceId.trim() : '';
  if (normalizedReferenceType !== 'general' && !normalizedReferenceId) {
    return res.status(400).json({ message: 'referenceId is required for application and withdrawal escalations' });
  }

  const escalationRecord = {
    escalationId: `DCE-${uuidv4()}`,
    createdAtUtc: new Date().toISOString(),
    requestedBy: req.user.email,
    referenceType: normalizedReferenceType,
    referenceId: normalizedReferenceId || null,
    severity: normalizedSeverity,
    reason: normalizedReason,
    status: 'submitted_pending_review',
    sovereignStackGuardrail: 'Escalation intake only. No payment/settlement execution performed by this endpoint',
  };

  escalationRequests.unshift(escalationRecord);

  return res.status(201).json({
    message: 'Dragon Crown escalation submitted',
    escalation: escalationRecord,
  });
});

app.get('/api/dragon-crown/escalations/mine', authenticateToken, (req, res) => {
  const records = escalationRequests.filter((entry) => {
    if (req.user.role === 'superadmin') {
      return true;
    }
    return entry.requestedBy === req.user.email;
  });

  return res.json({ escalations: records });
});

app.get('/api/dragon-crown/omega-ultra-profile', authenticateToken, (req, res) => {
  return res.json({
    generatedAtUtc: new Date().toISOString(),
    profile: getOmegaUltraProfile(),
  });
});

app.get('/api/dragon-crown/monitoring', authenticateToken, requireSuperAdmin, (req, res) => {
  const applicationsSummary = summarizeStatuses(applicationRequests);
  const withdrawalsSummary = summarizeStatuses(withdrawalRequests);
  const escalationsSummary = summarizeStatuses(escalationRequests);

  return res.json({
    generatedAtUtc: new Date().toISOString(),
    monitoring: {
      applications: {
        ...applicationsSummary,
        recent: applicationRequests.slice(0, 10),
      },
      withdrawalRequests: {
        ...withdrawalsSummary,
        recent: withdrawalRequests.slice(0, 10),
      },
      escalations: {
        ...escalationsSummary,
        recent: escalationRequests.slice(0, 10),
      },
      omegaUltra: getOmegaUltraProfile(),
    },
  });
});

app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    version: '7.7.7',
    app: 'Dragon Crown / Welcome Portal API',
    omegaUltra: getOmegaUltraProfile(),
  });
});

app.listen(PORT, () => {
  console.log(`KoreNet Welcome Portal API running on port ${PORT}`);
  console.log(`Version: 7.7.7`);
  console.log(`Environment: ${process.env.NODE_ENV || 'development'}`);
});
