const fs = require('node:fs');
const catalog = JSON.parse(fs.readFileSync('config/krpt/canonical-trigger-catalog.json', 'utf8'));
const domain = catalog.domains.find((d) => d.id === 'CORRIDOR');
console.log(JSON.stringify(domain, null, 2));
