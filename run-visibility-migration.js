#!/usr/bin/env node

const { Client } = require('pg');
const fs = require('fs');
const path = require('path');

// Database configuration for Azure PostgreSQL
const dbConfig = {
  host: 'pgkipbixd4clvjcoae.postgres.database.azure.com',
  port: 5432,
  database: 'kip_cbs_dev',
  user: 'kipuser',
  password: 'KoreNet2025!',
  ssl: {
    rejectUnauthorized: false
  }
};

async function runMigration() {
  const client = new Client(dbConfig);
  
  try {
    console.log('Connecting to Azure PostgreSQL...');
    await client.connect();
    
    console.log('Reading migration file...');
    const migrationFile = path.join(__dirname, 'db', 'migrations', '001_create_visibility_tables.sql');
    const sql = fs.readFileSync(migrationFile, 'utf8');
    
    console.log('Executing visibility migration...');
    await client.query(sql);
    
    console.log('✅ Visibility migration completed successfully!');
    console.log('Created tables: cbs_posts, visibility_events, visibility_deadletter');
    
  } catch (error) {
    console.error('❌ Migration failed:', error.message);
    process.exit(1);
  } finally {
    await client.end();
  }
}

runMigration();