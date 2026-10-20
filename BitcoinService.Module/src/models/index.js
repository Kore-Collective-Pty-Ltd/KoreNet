const { Sequelize, DataTypes } = require('sequelize');

// Azure SQL / SQL Server only — PostgreSQL DSNs fail closed.
function sqlServerDialectOptions() {
  const url = process.env.DATABASE_URL || '';
  if (/^postgres(ql)?:\/\//i.test(url)) {
    throw new Error('PostgreSQL DSN rejected — Azure SQL/SQL Server only');
  }
  const m = /^mssql:\/\/(?:([^:@/]+)(?::([^@/]*))?@)?([^/:,]+)[,:]?(\d+)?\/([^?]+)/i.exec(url);
  if (m) {
    return { host: m[3], port: parseInt(m[4] || '1433', 10), database: m[5],
             username: decodeURIComponent(m[1] || ''), password: decodeURIComponent(m[2] || '') };
  }
  const ado = {};
  for (const part of url.split(';')) {
    const kv = part.split('=');
    if (kv.length >= 2) ado[kv[0].trim().toLowerCase()] = kv.slice(1).join('=').trim();
  }
  const serverRaw = ado['server'] || ado['data source'] || ado['host'] || '';
  const server = serverRaw.replace(/^tcp:/i, '');
  const comma = server.lastIndexOf(',');
  return {
    host: comma >= 0 ? server.slice(0, comma) : server,
    port: comma >= 0 ? parseInt(server.slice(comma + 1), 10) : 1433,
    database: ado['database'] || ado['initial catalog'] || 'KoreNetProd',
    username: ado['user id'] || ado['uid'] || ado['username'] || '',
    password: ado['password'] || ado['pwd'] || '',
  };
}

const dbCfg = sqlServerDialectOptions();
const sequelize = new Sequelize(dbCfg.database, dbCfg.username, dbCfg.password, {
    host: dbCfg.host,
    port: dbCfg.port,
    dialect: 'mssql',
    dialectOptions: {
      options: { encrypt: true, trustServerCertificate: false },
    },
    logging: process.env.NODE_ENV === 'development' ? console.log : false,
    pool: {
      max: 10,
      min: 0,
      acquire: 30000,
      idle: 10000
    }
  }
);

const Transaction = sequelize.define('Transaction', {
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  txid: {
    type: DataTypes.STRING,
    allowNull: false,
    unique: true
  },
  fromAccount: {
    type: DataTypes.STRING,
    allowNull: false
  },
  toAddress: {
    type: DataTypes.STRING,
    allowNull: false
  },
  amount: {
    type: DataTypes.DECIMAL(18, 8),
    allowNull: false
  },
  mode: {
    type: DataTypes.ENUM('full_node', 'bitgo', 'blockcypher', 'fireblocks'),
    allowNull: false
  },
  priority: {
    type: DataTypes.ENUM('low', 'medium', 'high'),
    defaultValue: 'medium'
  },
  status: {
    type: DataTypes.ENUM('pending', 'broadcasted', 'confirmed', 'failed'),
    defaultValue: 'pending'
  },
  createdAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  },
  updatedAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  }
});

const Confirmation = sequelize.define('Confirmation', {
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  txid: {
    type: DataTypes.STRING,
    allowNull: false,
    unique: true
  },
  confirmations: {
    type: DataTypes.INTEGER,
    defaultValue: 0
  },
  blockHeight: {
    type: DataTypes.INTEGER,
    allowNull: true
  },
  blockHash: {
    type: DataTypes.STRING,
    allowNull: true
  },
  updatedAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  }
});

const ComplianceCheck = sequelize.define('ComplianceCheck', {
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  address: {
    type: DataTypes.STRING,
    allowNull: false
  },
  amount: {
    type: DataTypes.DECIMAL(18, 8),
    allowNull: false
  },
  jurisdiction: {
    type: DataTypes.STRING,
    defaultValue: 'US'
  },
  overallRisk: {
    type: DataTypes.ENUM('LOW', 'MEDIUM', 'HIGH'),
    allowNull: false
  },
  riskScore: {
    type: DataTypes.INTEGER,
    defaultValue: 0
  },
  approved: {
    type: DataTypes.BOOLEAN,
    defaultValue: false
  },
  checkResults: {
    type: DataTypes.JSONB,
    allowNull: true
  },
  createdAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  }
});

const BridgeTransaction = sequelize.define('BridgeTransaction', {
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,
    primaryKey: true
  },
  swapId: {
    type: DataTypes.STRING,
    allowNull: false,
    unique: true
  },
  fromAsset: {
    type: DataTypes.STRING,
    allowNull: false
  },
  toAsset: {
    type: DataTypes.STRING,
    allowNull: false
  },
  inputAmount: {
    type: DataTypes.DECIMAL(18, 8),
    allowNull: false
  },
  outputAmount: {
    type: DataTypes.DECIMAL(18, 8),
    allowNull: false
  },
  fromAddress: {
    type: DataTypes.STRING,
    allowNull: false
  },
  toAddress: {
    type: DataTypes.STRING,
    allowNull: false
  },
  status: {
    type: DataTypes.ENUM('initiated', 'processing', 'completed', 'failed'),
    defaultValue: 'initiated'
  },
  priority: {
    type: DataTypes.ENUM('low', 'standard', 'high'),
    defaultValue: 'standard'
  },
  sourceTxHash: {
    type: DataTypes.STRING,
    allowNull: true
  },
  targetTxHash: {
    type: DataTypes.STRING,
    allowNull: true
  },
  estimatedCompletion: {
    type: DataTypes.DATE,
    allowNull: true
  },
  completedAt: {
    type: DataTypes.DATE,
    allowNull: true
  },
  createdAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  },
  updatedAt: {
    type: DataTypes.DATE,
    defaultValue: DataTypes.NOW
  }
});

Transaction.hasMany(Confirmation, { foreignKey: 'txid', sourceKey: 'txid' });
Confirmation.belongsTo(Transaction, { foreignKey: 'txid', targetKey: 'txid' });

async function initializeDatabase() {
  try {
    await sequelize.authenticate();
    console.log('Database connection established successfully.');
    
    await sequelize.sync({ alter: true });
    console.log('Database models synchronized.');
    
    return sequelize;
  } catch (error) {
    console.error('Unable to connect to the database:', error);
    throw error;
  }
}

module.exports = {
  sequelize,
  Transaction,
  Confirmation,
  ComplianceCheck,
  BridgeTransaction,
  initializeDatabase
};
