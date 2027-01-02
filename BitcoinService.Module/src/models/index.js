const { Sequelize, DataTypes } = require('sequelize');

if (!process.env.DATABASE_URL) {
  throw new Error('DATABASE_URL must be set; no default credentials are permitted');
}

if (!process.env.DATABASE_URL.startsWith('mssql://')) {
  throw new Error('DATABASE_URL must use the SQL Server dialect');
}

const sequelize = new Sequelize(
  process.env.DATABASE_URL,
  {
    dialect: 'mssql',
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
    type: DataTypes.TEXT,
    allowNull: true,
    get() {
      const value = this.getDataValue('checkResults');
      return value == null ? null : JSON.parse(value);
    },
    set(value) {
      this.setDataValue('checkResults', value == null ? null : JSON.stringify(value));
    }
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
