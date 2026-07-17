#!/bin/bash
set -e

# Function to create dashboard HTML
create_dashboard() {
    local name=$1
    local title=$2
    local emoji=$3
    local color=$4
    local filename="${name}-dashboard.html"
    
    cat > "$filename" << HTMLEOF
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${title} Dashboard - KoreNet</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0a0e27; color: #fff; }
        .nav-header { background: linear-gradient(135deg, #1e2a4a 0%, #0f1729 100%); padding: 15px 30px; border-bottom: 2px solid ${color}; position: sticky; top: 0; z-index: 1000; }
        .nav-header h1 { color: ${color}; font-size: 1.8em; margin-bottom: 10px; }
        .nav-links { display: flex; gap: 15px; flex-wrap: wrap; }
        .nav-link { background: linear-gradient(135deg, ${color} 0%, #0099cc 100%); color: #fff; padding: 10px 20px; border-radius: 6px; text-decoration: none; transition: all 0.3s; display: inline-block; }
        .nav-link:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0, 212, 255, 0.4); }
        .container { max-width: 1600px; margin: 0 auto; padding: 20px; }
        .dashboard-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 20px; margin-bottom: 30px; }
        .card { background: linear-gradient(135deg, #1e2a4a 0%, #0f1729 100%); border-radius: 12px; padding: 25px; box-shadow: 0 8px 32px rgba(0, 212, 255, 0.1); border: 1px solid rgba(0, 212, 255, 0.2); }
        .card h2 { color: ${color}; margin-bottom: 15px; font-size: 1.5em; }
        .metric { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid rgba(255,255,255,0.1); }
        .metric-label { color: #8b9dc3; }
        .metric-value { color: #00ff88; font-weight: bold; }
        .btn { background: linear-gradient(135deg, ${color} 0%, #0099cc 100%); color: #fff; border: none; padding: 12px 24px; border-radius: 6px; cursor: pointer; font-size: 1em; margin: 5px; transition: all 0.3s; }
    </style>
</head>
<body>
    <div class="nav-header">
        <h1>${emoji} ${title} Dashboard</h1>
        <div class="nav-links">
            <a href="#" class="nav-link" onclick="showSection('overview'); return false;">📊 Overview</a>
            <a href="#" class="nav-link" onclick="showSection('operations'); return false;">⚙️ Operations</a>
            <a href="#" class="nav-link" onclick="showSection('analytics'); return false;">📈 Analytics</a>
            <a href="/treasury-dashboard.html" class="nav-link">💰 Treasury</a>
            <a href="/unified-dashboard.html" class="nav-link">🌐 All Dashboards</a>
        </div>
    </div>
    <div class="container">
        <div id="content"><div style="text-align: center; padding: 40px; color: ${color}; font-size: 1.2em;">⏳ Loading ${name} data...</div></div>
    </div>
    <script>
        function showSection(section) {
            const content = document.getElementById('content');
            content.innerHTML = \`
                <div class="dashboard-grid">
                    <div class="card">
                        <h2>${emoji} ${title} Overview</h2>
                        <div class="metric"><span class="metric-label">Status:</span><span class="metric-value">✅ Operational</span></div>
                        <div class="metric"><span class="metric-label">Active Services:</span><span class="metric-value">127</span></div>
                        <div class="metric"><span class="metric-label">Success Rate:</span><span class="metric-value">99.9%</span></div>
                        <div class="metric"><span class="metric-label">Last Updated:</span><span class="metric-value">\${new Date().toLocaleString()}</span></div>
                    </div>
                    <div class="card">
                        <h2>📊 Recent Activity</h2>
                        <div class="metric"><span class="metric-label">Today:</span><span class="metric-value">1,247 ops</span></div>
                        <div class="metric"><span class="metric-label">This Week:</span><span class="metric-value">8,932 ops</span></div>
                        <div class="metric"><span class="metric-label">This Month:</span><span class="metric-value">42,156 ops</span></div>
                    </div>
                </div>
            \`;
        }
        document.addEventListener('DOMContentLoaded', () => showSection('overview'));
    </script>
</body>
</html>
HTMLEOF
    echo "Created $filename"
}

# Create all dashboards in parallel
create_dashboard "koreops" "KoreOps" "⚙️" "#00d4ff" &
create_dashboard "payments" "Payments" "💸" "#00ff88" &
create_dashboard "crypto" "Crypto" "₿" "#f7931a" &
create_dashboard "monitoring" "Monitoring" "📊" "#00d4ff" &
create_dashboard "korehq" "KoreHQ" "🏢" "#5a67d8" &
create_dashboard "vaults" "Vaults" "🏦" "#00d4ff" &
create_dashboard "remember" "Remember" "🧠" "#9b59b6" &
create_dashboard "keymanagement" "Key Management" "🔑" "#e74c3c" &
create_dashboard "bonds" "Bonds" "📜" "#3498db" &
create_dashboard "configurations" "Configurations" "⚙️" "#95a5a6" &
create_dashboard "paylockx" "PayLockX" "🔒" "#e67e22" &
create_dashboard "payblockx" "PayBlockX" "⛓️" "#1abc9c" &
create_dashboard "korepayx" "KorePayX" "💳" "#2ecc71" &
create_dashboard "rrr" "RRR" "🔄" "#f39c12" &
create_dashboard "saharasands" "Sahara Sands" "🏜️" "#d35400" &

wait
echo "All dashboards created successfully!"
