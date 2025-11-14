const express = require('express');
const cors = require('cors');
const jwt = require('jsonwebtoken');
const bcrypt = require('bcryptjs');
const fs = require('fs');
const path = require('path');
const archiver = require('archiver');

const app = express();
const PORT = process.env.PORT || 3001;
const JWT_SECRET = process.env.JWT_SECRET || 'korenet-JWT-Secret-Key-2024-Production-Grade';

app.use(cors());
app.use(express.json());

const users = [
  {
    id: 1,
    email: 'admin@korenet.cloud',
    password: bcrypt.hashSync('admin123', 10),
    role: 'superadmin',
    bank: null,
  },
  {
    id: 2,
    email: 'capitec@korenet.cloud',
    password: bcrypt.hashSync('capitec123', 10),
    role: 'bank_user',
    bank: 'capitec',
  },
];

const authenticateToken = (req, res, next) => {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1];

  if (!token) {
    return res.status(401).json({ message: 'Access token required' });
  }

  jwt.verify(token, JWT_SECRET, (err, user) => {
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

app.post('/api/auth/login', async (req, res) => {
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
    { expiresIn: '24h' }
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

app.get('/api/auth/profile', authenticateToken, (req, res) => {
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

app.get('/api/welcome-packs/:packId/download', authenticateToken, async (req, res) => {
  const { packId } = req.params;
  
  if (req.user.role !== 'superadmin' && req.user.bank !== packId && packId !== 'sarb') {
    return res.status(403).json({ message: 'Access denied to this welcome pack' });
  }

  const packPath = path.join(__dirname, '../../welcome-packs', packId);
  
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
