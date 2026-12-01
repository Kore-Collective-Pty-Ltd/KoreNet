/**
 * KoreNet Symbolic Login Authentication System
 * 
 * Complete JWT-based authentication microservice with:
 * - Azure SQL / SQL Server database integration with connection pooling
 * - Role-based access control (admin, user)
 * - Security features: rate limiting, account lockout, audit logging
 * - KoreNet 7-layer architecture integration
 * - Settlement permissions and blockchain DID support
 * - Production-ready with comprehensive error handling
 * - Health monitoring and graceful shutdown
 */

require('dotenv').config();
const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const rateLimit = require('express-rate-limit');
const bcrypt = require('bcrypt');
const jwt = require('jsonwebtoken');
const sql = require('mssql');
const winston = require('winston');

// Initialize Express app
const app = express();
const PORT = process.env.PORT || 3001;

// Configure Winston Logger
const logger = winston.createLogger({
  level: process.env.LOG_LEVEL || 'info',
  format: winston.format.combine(
    winston.format.timestamp(),
    winston.format.errors({ stack: true }),
    winston.format.json()
  ),
  defaultMeta: { service: 'symbolic-login' },
  transports: [
    new winston.transports.File({ filename: 'logs/error.log', level: 'error' }),
    new winston.transports.File({ filename: 'logs/combined.log' }),
    new winston.transports.Console({
      format: winston.format.simple()
    })
  ]
});

// Database connection pool — Azure SQL / SQL Server (KoreNetProd authoritative).
// DATABASE_URL may be an ADO string ("Server=host,1433;Database=...;User Id=...;Password=...;Encrypt=true")
// or an mssql:// URL. PostgreSQL DSNs are rejected — fail closed.
function buildSqlConfig() {
  const url = process.env.DATABASE_URL || '';
  if (/^postgres(ql)?:\/\//i.test(url)) {
    throw new Error('PostgreSQL DSN rejected — Azure SQL/SQL Server only');
  }
  if (url) {
    return url;
  }
  return {
    server: process.env.DB_HOST || '',
    port: parseInt(process.env.DB_PORT || '1433', 10),
    user: process.env.DB_USER,
    password: process.env.DB_PASS,
    database: process.env.DB_NAME || 'KoreNetProd',
    options: { encrypt: true, trustServerCertificate: false },
    pool: { max: 20, idleTimeoutMillis: 30000 },
    connectionTimeout: 15000,
    requestTimeout: 30000,
  };
}

const poolPromise = sql.connect(buildSqlConfig());
poolPromise.catch((err) => {
  logger.error('SQL Server pool connection failed:', err);
});

// Minimal PostgreSQL-flavoured SQL -> T-SQL translation for the queries below.
function toTsql(text) {
  let t = text;

  // RETURNING a, b, ... -> OUTPUT INSERTED.a, INSERTED.b (T-SQL placement differs
  // per statement type: INSERT puts OUTPUT before VALUES, UPDATE before WHERE).
  const ret = /\bRETURNING\s+([a-zA-Z0-9_,.\s*]+?)\s*;?\s*$/i.exec(t);
  if (ret) {
    const cols = ret[1].trim() === '*'
      ? 'INSERTED.*'
      : ret[1].split(',').map((c) => 'INSERTED.' + c.trim()).join(', ');
    t = t.slice(0, ret.index);
    if (/^\s*INSERT\s/i.test(t)) {
      t = t.replace(/\bVALUES\b/i, 'OUTPUT ' + cols + ' VALUES');
    } else if (/^\s*UPDATE\s/i.test(t)) {
      t = t.replace(/\bWHERE\b/i, 'OUTPUT ' + cols + ' WHERE');
    }
  }

  t = t.replace(/\$(\d+)/g, '@p$1');
  t = t.replace(/\bNOW\(\)/gi, 'SYSUTCDATETIME()');
  t = t.replace(/\bILIKE\b/gi, 'LIKE');
  t = t.replace(/=\s*true\b/gi, '= 1').replace(/=\s*false\b/gi, '= 0');
  t = t.replace(/,\s*true\b/gi, ', 1').replace(/,\s*false\b/gi, ', 0');
  t = t.replace(/\bLIMIT\s+(@\w+)\s+OFFSET\s+(@\w+)/gi, 'OFFSET $2 ROWS FETCH NEXT $1 ROWS ONLY');
  return t;
}

// pg-style pool facade: query(text, params) -> { rows, rowCount }
const pool = {
  query: async (text, params = []) => {
    const p = await poolPromise;
    const req = p.request();
    params.forEach((v, i) => {
      // JSON columns are nvarchar(max) — serialise objects before binding.
      if (v !== null && typeof v === 'object' && !(v instanceof Date) && !Buffer.isBuffer(v)) {
        v = JSON.stringify(v);
      }
      req.input('p' + (i + 1), v);
    });
    const r = await req.query(toTsql(text));
    const rows = r.recordset || [];
    return { rows, rowCount: r.rowsAffected ? r.rowsAffected[0] : rows.length };
  },
  end: async () => {
    const p = await poolPromise;
    await p.close();
  },
};

// Global error handler for unhandled promise rejections
process.on('unhandledRejection', (reason, promise) => {
  logger.error('Unhandled Rejection at:', promise, 'reason:', reason);
});

// Trust proxy for Container Apps environment
app.set('trust proxy', true);

// Security Middleware
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'", "'unsafe-inline'"],
      styleSrc: ["'self'", "'unsafe-inline'"],
      imgSrc: ["'self'", "data:", "https:"],
    },
  },
  hsts: {
    maxAge: 31536000,
    includeSubDomains: true,
    preload: true
  }
}));

app.use(cors({
  origin: process.env.ALLOWED_ORIGINS?.split(',') || ['http://localhost:3000'],
  credentials: true,
  methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
  allowedHeaders: ['Content-Type', 'Authorization', 'X-Requested-With']
}));

// Rate limiting
const limiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100, // limit each IP to 100 requests per windowMs
  message: 'Too many requests from this IP, please try again later.',
  standardHeaders: true,
  legacyHeaders: false,
});

const authLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 5, // limit each IP to 5 requests per windowMs for auth endpoints
  message: 'Too many authentication attempts, please try again later.',
  standardHeaders: true,
  legacyHeaders: false,
});

app.use(limiter);
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true }));

// Request logging middleware
app.use((req, res, next) => {
  logger.info(`${req.method} ${req.path}`, {
    ip: req.ip,
    userAgent: req.get('User-Agent'),
    timestamp: new Date().toISOString()
  });
  next();
});

// JWT Authentication Middleware
const authenticateToken = async (req, res, next) => {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1];

  if (!token) {
    return res.status(401).json({ error: 'Access token required' });
  }

  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET);
    
    // Check if user still exists and is active
    const user = await pool.query(
      'SELECT id, email, role, is_active, last_login FROM users WHERE id = $1 AND is_active = true',
      [decoded.userId]
    );

    if (user.rows.length === 0) {
      return res.status(401).json({ error: 'Invalid token - user not found or inactive' });
    }

    req.user = { ...decoded, ...user.rows[0] };
    next();
  } catch (error) {
    logger.error('Token verification failed:', error);
    return res.status(403).json({ error: 'Invalid or expired token' });
  }
};

// Role-based authorization middleware
const requireRole = (roles) => {
  return (req, res, next) => {
    if (!req.user) {
      return res.status(401).json({ error: 'Authentication required' });
    }

    const userRole = req.user.role;
    if (!roles.includes(userRole)) {
      logger.warn(`Access denied for user ${req.user.id} with role ${userRole}. Required: ${roles.join(', ')}`);
      return res.status(403).json({ error: 'Insufficient permissions' });
    }

    next();
  };
};

// Audit logging function
const auditLog = async (action, userId, details = {}) => {
  try {
    await pool.query(
      'INSERT INTO audit_logs (action, user_id, details, timestamp) VALUES ($1, $2, $3, NOW())',
      [action, userId, JSON.stringify(details)]
    );
  } catch (error) {
    logger.error('Audit logging failed:', error);
  }
};

// Health Check Endpoint
app.get('/health', async (req, res) => {
  try {
    // Check database connectivity
    const dbCheck = await pool.query('SELECT 1');
    
    res.status(200).json({
      status: 'healthy',
      timestamp: new Date().toISOString(),
      services: {
        database: 'connected',
        server: 'running'
      },
      version: process.env.npm_package_version || '1.0.0'
    });
  } catch (error) {
    logger.error('Health check failed:', error);
    res.status(503).json({
      status: 'unhealthy',
      timestamp: new Date().toISOString(),
      error: error.message
    });
  }
});

// User Registration
app.post('/api/auth/register', authLimiter, async (req, res) => {
  try {
    const { email, password, firstName, lastName, role = 'user' } = req.body;

    // Validation
    if (!email || !password || !firstName || !lastName) {
      return res.status(400).json({ error: 'All fields are required' });
    }

    if (password.length < 8) {
      return res.status(400).json({ error: 'Password must be at least 8 characters long' });
    }

    // Check if user already exists
    const existingUser = await pool.query('SELECT id FROM users WHERE email = $1', [email.toLowerCase()]);
    if (existingUser.rows.length > 0) {
      return res.status(409).json({ error: 'User already exists' });
    }

    // Hash password
    const saltRounds = 12;
    const hashedPassword = await bcrypt.hash(password, saltRounds);

    // Create user
    const result = await pool.query(
      `INSERT INTO users (email, password_hash, first_name, last_name, role, created_at, is_active)
       VALUES ($1, $2, $3, $4, $5, NOW(), true)
       RETURNING id, email, first_name, last_name, role, created_at`,
      [email.toLowerCase(), hashedPassword, firstName, lastName, role]
    );

    const newUser = result.rows[0];

    // Audit log
    await auditLog('USER_REGISTERED', newUser.id, { email, role });

    logger.info(`User registered: ${email}`);

    res.status(201).json({
      message: 'User registered successfully',
      user: {
        id: newUser.id,
        email: newUser.email,
        firstName: newUser.first_name,
        lastName: newUser.last_name,
        role: newUser.role,
        createdAt: newUser.created_at
      }
    });

  } catch (error) {
    logger.error('Registration failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// User Login
app.post('/api/auth/login', authLimiter, async (req, res) => {
  try {
    const { email, password } = req.body;

    if (!email || !password) {
      return res.status(400).json({ error: 'Email and password are required' });
    }

    // Get user with login attempts
    const userResult = await pool.query(
      `SELECT id, email, password_hash, first_name, last_name, role, is_active, 
              failed_login_attempts, account_locked_until
       FROM users WHERE email = $1`,
      [email.toLowerCase()]
    );

    if (userResult.rows.length === 0) {
      await auditLog('LOGIN_FAILED', null, { email, reason: 'user_not_found' });
      return res.status(401).json({ error: 'Invalid credentials' });
    }

    const user = userResult.rows[0];

    // Check if account is locked
    if (user.account_locked_until && new Date(user.account_locked_until) > new Date()) {
      await auditLog('LOGIN_FAILED', user.id, { email, reason: 'account_locked' });
      return res.status(423).json({ 
        error: 'Account temporarily locked due to multiple failed login attempts',
        lockedUntil: user.account_locked_until
      });
    }

    // Check if account is active
    if (!user.is_active) {
      await auditLog('LOGIN_FAILED', user.id, { email, reason: 'account_inactive' });
      return res.status(401).json({ error: 'Account is inactive' });
    }

    // Verify password
    const validPassword = await bcrypt.compare(password, user.password_hash);
    
    if (!validPassword) {
      // Increment failed login attempts
      const failedAttempts = user.failed_login_attempts + 1;
      let updateQuery = 'UPDATE users SET failed_login_attempts = $1 WHERE id = $2';
      let queryParams = [failedAttempts, user.id];

      // Lock account after 5 failed attempts for 30 minutes
      if (failedAttempts >= 5) {
        const lockUntil = new Date(Date.now() + 30 * 60 * 1000); // 30 minutes
        updateQuery = 'UPDATE users SET failed_login_attempts = $1, account_locked_until = $3 WHERE id = $2';
        queryParams = [failedAttempts, user.id, lockUntil];
      }

      await pool.query(updateQuery, queryParams);
      await auditLog('LOGIN_FAILED', user.id, { email, reason: 'invalid_password', attempts: failedAttempts });

      return res.status(401).json({ error: 'Invalid credentials' });
    }

    // Successful login - reset failed attempts and update last login
    await pool.query(
      `UPDATE users SET failed_login_attempts = 0, account_locked_until = NULL, last_login = NOW() 
       WHERE id = $1`,
      [user.id]
    );

    // Generate JWT tokens
    const accessToken = jwt.sign(
      { 
        userId: user.id, 
        email: user.email, 
        role: user.role,
        permissions: getPermissionsForRole(user.role)
      },
      process.env.JWT_SECRET,
      { expiresIn: process.env.JWT_EXPIRES_IN || '1h' }
    );

    const refreshToken = jwt.sign(
      { userId: user.id, type: 'refresh' },
      process.env.JWT_REFRESH_SECRET,
      { expiresIn: process.env.JWT_REFRESH_EXPIRES_IN || '7d' }
    );

    // Store refresh token
    await pool.query(
      'INSERT INTO refresh_tokens (user_id, token, expires_at) VALUES ($1, $2, $3)',
      [user.id, refreshToken, new Date(Date.now() + 7 * 24 * 60 * 60 * 1000)]
    );

    await auditLog('LOGIN_SUCCESS', user.id, { email });

    logger.info(`User logged in: ${email}`);

    res.json({
      message: 'Login successful',
      accessToken,
      refreshToken,
      user: {
        id: user.id,
        email: user.email,
        firstName: user.first_name,
        lastName: user.last_name,
        role: user.role,
        permissions: getPermissionsForRole(user.role)
      }
    });

  } catch (error) {
    logger.error('Login failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Get permissions for role
const getPermissionsForRole = (role) => {
  const permissions = {
    admin: [
      'user:read', 'user:write', 'user:delete',
      'settlement:read', 'settlement:write', 'settlement:execute',
      'blockchain:read', 'blockchain:write',
      'audit:read', 'system:admin'
    ],
    settlement_manager: [
      'user:read',
      'settlement:read', 'settlement:write', 'settlement:execute',
      'blockchain:read',
      'audit:read'
    ],
    user: [
      'user:read',
      'settlement:read',
      'blockchain:read'
    ]
  };

  return permissions[role] || permissions.user;
};

// Refresh Token
app.post('/api/auth/refresh', async (req, res) => {
  try {
    const { refreshToken } = req.body;

    if (!refreshToken) {
      return res.status(401).json({ error: 'Refresh token required' });
    }

    // Verify refresh token
    const decoded = jwt.verify(refreshToken, process.env.JWT_REFRESH_SECRET);

    if (decoded.type !== 'refresh') {
      return res.status(401).json({ error: 'Invalid token type' });
    }

    // Check if refresh token exists and is valid
    const tokenResult = await pool.query(
      'SELECT user_id FROM refresh_tokens WHERE token = $1 AND expires_at > NOW()',
      [refreshToken]
    );

    if (tokenResult.rows.length === 0) {
      return res.status(401).json({ error: 'Invalid or expired refresh token' });
    }

    // Get user details
    const userResult = await pool.query(
      'SELECT id, email, role, is_active FROM users WHERE id = $1 AND is_active = true',
      [decoded.userId]
    );

    if (userResult.rows.length === 0) {
      return res.status(401).json({ error: 'User not found or inactive' });
    }

    const user = userResult.rows[0];

    // Generate new access token
    const accessToken = jwt.sign(
      { 
        userId: user.id, 
        email: user.email, 
        role: user.role,
        permissions: getPermissionsForRole(user.role)
      },
      process.env.JWT_SECRET,
      { expiresIn: process.env.JWT_EXPIRES_IN || '1h' }
    );

    res.json({
      accessToken,
      user: {
        id: user.id,
        email: user.email,
        role: user.role,
        permissions: getPermissionsForRole(user.role)
      }
    });

  } catch (error) {
    logger.error('Token refresh failed:', error);
    res.status(401).json({ error: 'Invalid refresh token' });
  }
});

// User Profile
app.get('/api/auth/profile', authenticateToken, async (req, res) => {
  try {
    const userResult = await pool.query(
      `SELECT id, email, first_name, last_name, role, created_at, last_login, 
              blockchain_did, settlement_permissions
       FROM users WHERE id = $1`,
      [req.user.userId]
    );

    if (userResult.rows.length === 0) {
      return res.status(404).json({ error: 'User not found' });
    }

    const user = userResult.rows[0];

    res.json({
      id: user.id,
      email: user.email,
      firstName: user.first_name,
      lastName: user.last_name,
      role: user.role,
      createdAt: user.created_at,
      lastLogin: user.last_login,
      blockchainDid: user.blockchain_did,
      settlementPermissions: user.settlement_permissions,
      permissions: getPermissionsForRole(user.role)
    });

  } catch (error) {
    logger.error('Profile fetch failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Logout
app.post('/api/auth/logout', authenticateToken, async (req, res) => {
  try {
    const { refreshToken } = req.body;

    if (refreshToken) {
      // Remove refresh token from database
      await pool.query('DELETE FROM refresh_tokens WHERE token = $1', [refreshToken]);
    }

    await auditLog('LOGOUT', req.user.userId, {});

    res.json({ message: 'Logged out successfully' });

  } catch (error) {
    logger.error('Logout failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Admin Routes

// Get all users (admin only)
app.get('/api/admin/users', authenticateToken, requireRole(['admin']), async (req, res) => {
  try {
    const { page = 1, limit = 10, search = '' } = req.query;
    const offset = (page - 1) * limit;

    let query = `
      SELECT id, email, first_name, last_name, role, is_active, created_at, last_login,
             failed_login_attempts, account_locked_until
      FROM users
    `;
    let queryParams = [];

    if (search) {
      query += ` WHERE (email ILIKE $1 OR first_name ILIKE $1 OR last_name ILIKE $1)`;
      queryParams.push(`%${search}%`);
    }

    query += ` ORDER BY created_at DESC LIMIT $${queryParams.length + 1} OFFSET $${queryParams.length + 2}`;
    queryParams.push(limit, offset);

    const usersResult = await pool.query(query, queryParams);

    // Get total count
    let countQuery = 'SELECT COUNT(*) AS count FROM users';
    let countParams = [];
    if (search) {
      countQuery += ' WHERE (email ILIKE $1 OR first_name ILIKE $1 OR last_name ILIKE $1)';
      countParams.push(`%${search}%`);
    }

    const countResult = await pool.query(countQuery, countParams);
    const totalUsers = parseInt(countResult.rows[0].count);

    res.json({
      users: usersResult.rows,
      pagination: {
        page: parseInt(page),
        limit: parseInt(limit),
        total: totalUsers,
        pages: Math.ceil(totalUsers / limit)
      }
    });

  } catch (error) {
    logger.error('Admin users fetch failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Update user (admin only)
app.put('/api/admin/users/:userId', authenticateToken, requireRole(['admin']), async (req, res) => {
  try {
    const { userId } = req.params;
    const { role, isActive, settlementPermissions } = req.body;

    const result = await pool.query(
      `UPDATE users SET role = $1, is_active = $2, settlement_permissions = $3
       WHERE id = $4 RETURNING id, email, role, is_active`,
      [role, isActive, settlementPermissions, userId]
    );

    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'User not found' });
    }

    await auditLog('USER_UPDATED', req.user.userId, { 
      targetUserId: userId, 
      changes: { role, isActive, settlementPermissions } 
    });

    res.json({
      message: 'User updated successfully',
      user: result.rows[0]
    });

  } catch (error) {
    logger.error('Admin user update failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Get audit logs (admin only)
app.get('/api/admin/audit-logs', authenticateToken, requireRole(['admin']), async (req, res) => {
  try {
    const { page = 1, limit = 50, action = '', userId = '' } = req.query;
    const offset = (page - 1) * limit;

    let query = `
      SELECT al.*, u.email as user_email
      FROM audit_logs al
      LEFT JOIN users u ON al.user_id = u.id
    `;
    let queryParams = [];
    let whereConditions = [];

    if (action) {
      whereConditions.push(`al.action ILIKE $${queryParams.length + 1}`);
      queryParams.push(`%${action}%`);
    }

    if (userId) {
      whereConditions.push(`al.user_id = $${queryParams.length + 1}`);
      queryParams.push(userId);
    }

    if (whereConditions.length > 0) {
      query += ` WHERE ${whereConditions.join(' AND ')}`;
    }

    query += ` ORDER BY al.timestamp DESC LIMIT $${queryParams.length + 1} OFFSET $${queryParams.length + 2}`;
    queryParams.push(limit, offset);

    const logsResult = await pool.query(query, queryParams);

    res.json({
      logs: logsResult.rows,
      pagination: {
        page: parseInt(page),
        limit: parseInt(limit)
      }
    });

  } catch (error) {
    logger.error('Audit logs fetch failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Error handling middleware
app.use((error, req, res, next) => {
  logger.error('Unhandled error:', error);
  res.status(500).json({ error: 'Internal server error' });
});

// 404 handler
app.use('*', (req, res) => {
  res.status(404).json({ error: 'Endpoint not found' });
});

// Graceful shutdown
const gracefulShutdown = async (signal) => {
  logger.info(`Received ${signal}. Starting graceful shutdown...`);
  
  // Close database pool
  await pool.end();
  logger.info('Database pool closed.');
  
  process.exit(0);
};

process.on('SIGTERM', () => gracefulShutdown('SIGTERM'));
process.on('SIGINT', () => gracefulShutdown('SIGINT'));

// Start server
app.listen(PORT, () => {
  logger.info(`KoreNet Symbolic Login Authentication System running on port ${PORT}`);
  logger.info('Environment:', process.env.NODE_ENV || 'development');
});

module.exports = app;
