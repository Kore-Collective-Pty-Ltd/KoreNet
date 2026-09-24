const { Client } = require('pg');

async function testConnection() {
    // First connect to the default postgres database
    const client = new Client({
        host: 'pgkipbixd4clvjcoae.postgres.database.azure.com',
        port: 5432,
        user: 'kipuser',
        password: 'KoreNet2025!',
        database: 'postgres',
        ssl: { rejectUnauthorized: false }
    });

    try {
        console.log('Connecting to PostgreSQL...');
        await client.connect();
        console.log('✅ Connected successfully!');

        // Check if kip_cbs_dev database exists
        const result = await client.query("SELECT 1 FROM pg_database WHERE datname = 'kip_cbs_dev'");
        
        if (result.rows.length === 0) {
            console.log('Creating kip_cbs_dev database...');
            await client.query('CREATE DATABASE kip_cbs_dev');
            console.log('✅ Database kip_cbs_dev created successfully!');
        } else {
            console.log('✅ Database kip_cbs_dev already exists');
        }

        await client.end();
        
        // Now test connection to the target database
        const targetClient = new Client({
            host: 'pgkipbixd4clvjcoae.postgres.database.azure.com',
            port: 5432,
            user: 'kipuser',
            password: 'KoreNet2025!',
            database: 'kip_cbs_dev',
            ssl: { rejectUnauthorized: false }
        });

        console.log('Testing connection to kip_cbs_dev...');
        await targetClient.connect();
        console.log('✅ Connected to kip_cbs_dev successfully!');
        await targetClient.end();

    } catch (error) {
        console.error('❌ Connection failed:', error.message);
    }
}

testConnection();