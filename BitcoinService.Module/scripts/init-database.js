#!/usr/bin/env node

// RETIRED (PostgreSQL): CONCURRENTLY/IF NOT EXISTS index DDL is PG-only.
// KoreNetProd (Azure SQL) is authoritative; schema is owned by db/azure-sql DDL.
throw new Error("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.");

const { Sequelize } = require('sequelize');
const path = require('path');
require('dotenv').config();

const { initializeDatabase } = require('../src/models');

async function initializeProductionDatabase() {
  console.log('🚀 Initializing Bitcoin Service Database...');
  
  try {
    const sequelize = await initializeDatabase();
    
    console.log('✅ Database connection established successfully');
    
    await sequelize.sync({ force: false, alter: true });
    
    console.log('✅ Database tables synchronized successfully');
    
    await sequelize.authenticate();
    console.log('✅ Database authentication successful');
    
    console.log('📊 Creating database indexes...');
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_txid 
      ON transactions(txid);
    `);
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_status 
      ON transactions(status);
    `);
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_created_at 
      ON transactions(created_at);
    `);
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_confirmations_txid 
      ON confirmations(txid);
    `);
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_compliance_checks_address 
      ON compliance_checks(address);
    `);
    
    await sequelize.query(`
      CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_compliance_checks_risk_level 
      ON compliance_checks(risk_level);
    `);
    
    console.log('✅ Database indexes created successfully');
    
    await sequelize.close();
    
    console.log('🎉 Bitcoin Service database initialization completed successfully!');
    console.log('');
    console.log('Database is ready for production use.');
    
  } catch (error) {
    console.error('❌ Database initialization failed:', error);
    process.exit(1);
  }
}

if (require.main === module) {
  initializeProductionDatabase();
}

module.exports = { initializeProductionDatabase };
