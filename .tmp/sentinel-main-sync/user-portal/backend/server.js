const express = require('express');
const cors = require('cors');
const jwt = require('jsonwebtoken');
const bcrypt = require('bcryptjs');
const fs = require('fs');
const path = require('path');
const archiver = require('archiver');
const rateLimit = require('express-rate-limit');

const app = express();
const PORT = process.env.PORT || 3001;

const JWT_SECRET = process.env.JWT_SECRET;
if (!JWT_SECRET) {
  console.error('FATAL: JWT_SECRET environment variable is required');
  console.error('Please set JWT_SECRET before starting the server');
  process.exit(1);
}

const FRONTEND_ORIGIN = process.env.FRONTEND_ORIGIN || 'http://localhost:3000';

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

const requireSuperAdmin = (req, res, next) => {
  if (req.user.role !== 'superadmin') {
    return res.status(403).json({ message: 'Superadmin access required' });
  }
  next();
};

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
    },
  });
});

app.get('/health', (req, res) => {
  res.json({ status: 'healthy', version: '7.7.7' });
});

app.listen(PORT, () => {
  console.log(`KoreNet Welcome Portal API running on port ${PORT}`);
  console.log(`Version: 7.7.7`);
  console.log(`Environment: ${process.env.NODE_ENV || 'development'}`);
});
