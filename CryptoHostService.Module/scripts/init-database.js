/**
 * CryptoHost Database Initialization - Production Implementation
 * Implements Sequelize models for escrow, compliance, and file processing persistence
 * 
 * Patented Technology: Livinci Codex • General Benjii • KoreID
 */

// RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
throw new Error("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.");

const { Sequelize, DataTypes, Model } = require('sequelize');
const logger = require('../src/utils/logger');

// Database configuration from environment
const DB_HOST = process.env.CRYPTOHOST_DB_HOST || process.env.DB_HOST || 'localhost';
const DB_PORT = process.env.CRYPTOHOST_DB_PORT || process.env.DB_PORT || 5432;
const DB_NAME = process.env.CRYPTOHOST_DB_NAME || process.env.DB_NAME || 'cryptohost';
const DB_USER = process.env.CRYPTOHOST_DB_USER || process.env.DB_USER || 'korenet';
const DB_PASSWORD = process.env.CRYPTOHOST_DB_PASSWORD || process.env.DB_PASSWORD || '';
const DB_SSL = process.env.DB_SSL === 'true';

// Initialize Sequelize
const sequelize = new Sequelize(DB_NAME, DB_USER, DB_PASSWORD, {
  host: DB_HOST,
  port: DB_PORT,
  dialect: 'postgres',
  logging: (msg) => logger.debug(msg),
  dialectOptions: DB_SSL ? {
    ssl: {
      require: true,
      rejectUnauthorized: false
    }
  } : {},
  pool: {
    max: 10,
    min: 2,
    acquire: 30000,
    idle: 10000
  }
});

/**
 * Escrow Contract Model
 */
class EscrowContract extends Model {}
EscrowContract.init({
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  escrow_id: {
    type: DataTypes.STRING(64),
    allowNull: false,
    unique: true,
    index: true
  },
  party_a_wallet: {
    type: DataTypes.STRING(128),
    allowNull: false
  },
  party_b_wallet: {
    type: DataTypes.STRING(128),
    allowNull: false
  },
  asset_type: {
    type: DataTypes.STRING(32),
    allowNull: false
  },
  escrow_amount: {
    type: DataTypes.DECIMAL(28, 8),
    allowNull: false
  },
  status: {
    type: DataTypes.ENUM('CREATED', 'FUNDED', 'ACTIVE', 'RELEASED', 'CANCELLED', 'DISPUTED'),
    defaultValue: 'CREATED'
  },
  smart_contract_address: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  transaction_hash: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  release_conditions: {
    type: DataTypes.JSONB,
    defaultValue: []
  },
  compliance_verified: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  quantum_secured: {
    type: DataTypes.BOOLEAN,
    defaultValue: true
  },
  fabric_reference: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  released_at: {
    type: DataTypes.DATE,
    allowNull: true
  },
  cancelled_at: {
    type: DataTypes.DATE,
    allowNull: true
  },
  metadata: {
    type: DataTypes.JSONB,
    defaultValue: {}
  }
}, {
  sequelize,
  modelName: 'EscrowContract',
  tableName: 'cryptohost_escrow_contracts',
  timestamps: true,
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  indexes: [
    { fields: ['party_a_wallet'] },
    { fields: ['party_b_wallet'] },
    { fields: ['status'] },
    { fields: ['created_at'] }
  ]
});

/**
 * Compliance Report Model
 */
class ComplianceReport extends Model {}
ComplianceReport.init({
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  report_id: {
    type: DataTypes.STRING(64),
    allowNull: false,
    unique: true,
    index: true
  },
  vault_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  transaction_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  jurisdiction: {
    type: DataTypes.STRING(32),
    defaultValue: 'International'
  },
  compliance_notes: {
    type: DataTypes.TEXT,
    allowNull: true
  },
  status: {
    type: DataTypes.ENUM('SUBMITTED', 'PENDING', 'APPROVED', 'REJECTED', 'UNDER_REVIEW'),
    defaultValue: 'SUBMITTED'
  },
  frameworks_validated: {
    type: DataTypes.ARRAY(DataTypes.STRING),
    defaultValue: []
  },
  validation_results: {
    type: DataTypes.JSONB,
    defaultValue: {}
  },
  risk_score: {
    type: DataTypes.STRING(16),
    allowNull: true
  },
  aml_status: {
    type: DataTypes.STRING(32),
    allowNull: true
  },
  kyc_verified: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  sanctions_cleared: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  koresafe_verified: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  fabric_reference: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  submitted_at: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  },
  reviewed_at: {
    type: DataTypes.DATE,
    allowNull: true
  },
  reviewer_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  metadata: {
    type: DataTypes.JSONB,
    defaultValue: {}
  }
}, {
  sequelize,
  modelName: 'ComplianceReport',
  tableName: 'cryptohost_compliance_reports',
  timestamps: true,
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  indexes: [
    { fields: ['vault_id'] },
    { fields: ['transaction_id'] },
    { fields: ['status'] },
    { fields: ['jurisdiction'] },
    { fields: ['submitted_at'] }
  ]
});

/**
 * Audit Trail Model
 */
class AuditTrail extends Model {}
AuditTrail.init({
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  audit_id: {
    type: DataTypes.STRING(64),
    allowNull: false,
    unique: true,
    index: true
  },
  operation_id: {
    type: DataTypes.STRING(128),
    allowNull: false
  },
  operation_type: {
    type: DataTypes.STRING(64),
    allowNull: false
  },
  details: {
    type: DataTypes.JSONB,
    defaultValue: {}
  },
  immutable_hash: {
    type: DataTypes.STRING(128),
    allowNull: false
  },
  sentinel_trace: {
    type: DataTypes.UUID,
    allowNull: true
  },
  source: {
    type: DataTypes.STRING(64),
    defaultValue: 'cryptohost'
  },
  regulatory_compliant: {
    type: DataTypes.BOOLEAN,
    defaultValue: true
  },
  fabric_reference: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  ull_broadcast: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  }
}, {
  sequelize,
  modelName: 'AuditTrail',
  tableName: 'cryptohost_audit_trail',
  timestamps: true,
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  indexes: [
    { fields: ['operation_id'] },
    { fields: ['operation_type'] },
    { fields: ['created_at'] },
    { fields: ['immutable_hash'] }
  ]
});

/**
 * File Processing Record Model
 */
class FileProcessingRecord extends Model {}
FileProcessingRecord.init({
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  processing_id: {
    type: DataTypes.STRING(64),
    allowNull: false,
    unique: true,
    index: true
  },
  transaction_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  session_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  file_type: {
    type: DataTypes.STRING(32),
    allowNull: false
  },
  file_size: {
    type: DataTypes.INTEGER,
    allowNull: true
  },
  content_hash: {
    type: DataTypes.STRING(128),
    allowNull: false
  },
  status: {
    type: DataTypes.ENUM('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED'),
    defaultValue: 'PENDING'
  },
  quantum_seal: {
    type: DataTypes.STRING(256),
    allowNull: true
  },
  quantum_protected: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  koresafe_verified: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  compliance_verified: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  extracted_data: {
    type: DataTypes.JSONB,
    defaultValue: {}
  },
  validation_results: {
    type: DataTypes.JSONB,
    defaultValue: []
  },
  storage_reference: {
    type: DataTypes.STRING(256),
    allowNull: true
  },
  fabric_reference: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  error_message: {
    type: DataTypes.TEXT,
    allowNull: true
  },
  processed_at: {
    type: DataTypes.DATE,
    allowNull: true
  }
}, {
  sequelize,
  modelName: 'FileProcessingRecord',
  tableName: 'cryptohost_file_processing',
  timestamps: true,
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  indexes: [
    { fields: ['transaction_id'] },
    { fields: ['session_id'] },
    { fields: ['file_type'] },
    { fields: ['status'] },
    { fields: ['content_hash'] }
  ]
});

/**
 * KoreSafe Session Model
 */
class KoreSafeSession extends Model {}
KoreSafeSession.init({
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  session_id: {
    type: DataTypes.STRING(128),
    allowNull: false,
    unique: true,
    index: true
  },
  vault_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  status: {
    type: DataTypes.ENUM('ACTIVE', 'EXPIRED', 'TERMINATED'),
    defaultValue: 'ACTIVE'
  },
  quantum_key_id: {
    type: DataTypes.STRING(128),
    allowNull: true
  },
  encryption_algorithm: {
    type: DataTypes.STRING(64),
    defaultValue: 'AES-256-GCM'
  },
  operations_count: {
    type: DataTypes.INTEGER,
    defaultValue: 0
  },
  last_activity: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  },
  expires_at: {
    type: DataTypes.DATE,
    allowNull: true
  },
  metadata: {
    type: DataTypes.JSONB,
    defaultValue: {}
  }
}, {
  sequelize,
  modelName: 'KoreSafeSession',
  tableName: 'cryptohost_koresafe_sessions',
  timestamps: true,
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  indexes: [
    { fields: ['vault_id'] },
    { fields: ['status'] },
    { fields: ['expires_at'] }
  ]
});

// Define associations
EscrowContract.hasMany(AuditTrail, { foreignKey: 'operation_id', sourceKey: 'escrow_id', as: 'auditTrails' });
ComplianceReport.hasMany(AuditTrail, { foreignKey: 'operation_id', sourceKey: 'report_id', as: 'auditTrails' });
FileProcessingRecord.belongsTo(KoreSafeSession, { foreignKey: 'session_id', targetKey: 'session_id', as: 'session' });

/**
 * Initialize database and sync models
 */
async function initializeDatabase(options = {}) {
  const { force = false, alter = false } = options;
  
  try {
    logger.info('Initializing CryptoHost database...');
    logger.info(`Database: ${DB_HOST}:${DB_PORT}/${DB_NAME}`);
    
    // Test connection
    await sequelize.authenticate();
    logger.info('Database connection established successfully');
    
    // Sync models
    const syncOptions = { force, alter };
    
    await EscrowContract.sync(syncOptions);
    logger.info('EscrowContract model synchronized');
    
    await ComplianceReport.sync(syncOptions);
    logger.info('ComplianceReport model synchronized');
    
    await AuditTrail.sync(syncOptions);
    logger.info('AuditTrail model synchronized');
    
    await FileProcessingRecord.sync(syncOptions);
    logger.info('FileProcessingRecord model synchronized');
    
    await KoreSafeSession.sync(syncOptions);
    logger.info('KoreSafeSession model synchronized');
    
    logger.info('Database initialization completed successfully');
    
    return {
      success: true,
      message: 'CryptoHost database initialized',
      timestamp: new Date().toISOString(),
      models: ['EscrowContract', 'ComplianceReport', 'AuditTrail', 'FileProcessingRecord', 'KoreSafeSession'],
      database: {
        host: DB_HOST,
        port: DB_PORT,
        name: DB_NAME,
        ssl: DB_SSL
      }
    };
  } catch (error) {
    logger.error('Database initialization failed:', error);
    throw error;
  }
}

/**
 * Close database connection
 */
async function closeDatabase() {
  try {
    await sequelize.close();
    logger.info('Database connection closed');
  } catch (error) {
    logger.error('Error closing database connection:', error);
    throw error;
  }
}

// Run if executed directly
if (require.main === module) {
  const args = process.argv.slice(2);
  const force = args.includes('--force');
  const alter = args.includes('--alter');
  
  initializeDatabase({ force, alter })
    .then(result => {
      console.log('Database initialization successful:', JSON.stringify(result, null, 2));
      process.exit(0);
    })
    .catch(error => {
      console.error('Database initialization failed:', error.message);
      process.exit(1);
    });
}

module.exports = {
  sequelize,
  initializeDatabase,
  closeDatabase,
  models: {
    EscrowContract,
    ComplianceReport,
    AuditTrail,
    FileProcessingRecord,
    KoreSafeSession
  }
};
