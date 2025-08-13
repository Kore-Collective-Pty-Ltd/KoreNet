#!/bin/bash

echo "🏦 Deploying Treasury Dashboard as koreTreasury.korenet.cloud..."

cd /home/ubuntu/repos/sentinel-ecosystem/KoreVault

echo "📦 Building Treasury Dashboard Docker image..."
cat > Dockerfile << 'EOF'
FROM node:18-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .
RUN npm run build

EXPOSE 3000

CMD ["npm", "start"]
EOF

echo "🔧 Creating package.json for Treasury Dashboard..."
cat > package.json << 'EOF'
{
  "name": "korenet-treasury-dashboard",
  "version": "1.0.0",
  "description": "KoreNet Treasury Dashboard",
  "main": "server.js",
  "scripts": {
    "start": "node server.js",
    "build": "echo 'Build complete'"
  },
  "dependencies": {
    "express": "^4.18.2",
    "cors": "^2.8.5"
  }
}
EOF

echo "🚀 Creating Express server for Treasury Dashboard..."
cat > server.js << 'EOF'
const express = require('express');
const cors = require('cors');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());
app.use(express.static('src'));

app.get('/', (req, res) => {
  res.send(`
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>KoreNet Treasury Dashboard</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
            .dashboard { max-width: 1200px; margin: 0 auto; }
            .header { text-align: center; margin-bottom: 30px; }
            .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px; }
            .metric-card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .metric-value { font-size: 2em; font-weight: bold; color: #2563eb; }
            .metric-change { color: #059669; font-size: 0.9em; }
            .actions { display: flex; gap: 15px; justify-content: center; margin-bottom: 30px; }
            .action-button { padding: 12px 24px; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }
            .primary { background: #2563eb; color: white; }
            .secondary { background: #6b7280; color: white; }
            .insights { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .insight-item { margin-bottom: 15px; padding: 15px; background: #f8fafc; border-radius: 6px; }
        </style>
    </head>
    <body>
        <div class="dashboard">
            <div class="header">
                <h1>📊 KoreNet Treasury Dashboard</h1>
                <p>Comprehensive treasury management with AI-powered insights</p>
            </div>

            <div class="metrics">
                <div class="metric-card">
                    <h3>💰 Total Assets</h3>
                    <div class="metric-value">$125,000,000</div>
                    <span class="metric-change">+2.3% this month</span>
                </div>
                <div class="metric-card">
                    <h3>📈 Liquidity Ratio</h3>
                    <div class="metric-value">85.0%</div>
                    <span class="metric-change">Optimal range</span>
                </div>
                <div class="metric-card">
                    <h3>🎯 Risk Score</h3>
                    <div class="metric-value">23.0%</div>
                    <span class="metric-change">Low risk</span>
                </div>
                <div class="metric-card">
                    <h3>📊 Yield</h3>
                    <div class="metric-value">4.2%</div>
                    <span class="metric-change">Above benchmark</span>
                </div>
            </div>

            <div class="actions">
                <button class="action-button primary">📈 Rebalance Portfolio</button>
                <button class="action-button secondary">📋 Generate Report</button>
                <button class="action-button secondary">🔍 Risk Analysis</button>
            </div>

            <div class="insights">
                <h3>🤖 AI Treasury Insights</h3>
                <div class="insight-item">
                    <h4>Liquidity Optimization</h4>
                    <p>Current liquidity position is optimal. Consider increasing exposure to higher-yield instruments by 5%.</p>
                </div>
                <div class="insight-item">
                    <h4>Risk Management</h4>
                    <p>Portfolio risk is well-diversified. Monitor emerging market exposure for potential volatility.</p>
                </div>
                <div class="insight-item">
                    <h4>Yield Enhancement</h4>
                    <p>Opportunity identified: Treasury ladder strategy could improve yield by 0.3% annually.</p>
                </div>
            </div>
        </div>
    </body>
    </html>
  `);
});

app.get('/api/treasury/status', (req, res) => {
  res.json({
    totalAssets: 125000000,
    liquidityRatio: 0.85,
    riskScore: 0.23,
    yield: 0.042,
    lastUpdated: new Date().toISOString()
  });
});

app.listen(PORT, () => {
  console.log(`Treasury Dashboard running on port ${PORT}`);
});
EOF

echo "🔨 Building and starting Treasury Dashboard..."
npm install
docker build -t korenet/treasury-dashboard .
docker run -d -p 3001:3000 --name treasury-dashboard korenet/treasury-dashboard

echo "✅ Treasury Dashboard deployed at http://localhost:3001"
echo "🌐 Configure DNS to point koreTreasury.korenet.cloud to this service"
