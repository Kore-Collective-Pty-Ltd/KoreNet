const { execSync } = require('child_process');
const ns = process.argv[2] || 'default';
const dep = process.argv[3] || 'korenet-api';
try {
  const o = JSON.parse(execSync(`kubectl get deploy ${dep} -n ${ns} -o json`, { maxBuffer: 1 << 26 }).toString());
  const c = o.spec.template.spec.containers[0];
  console.log('image:', c.image);
  (c.env || []).forEach(e => {
    if (/STANDARD|ISO20022|SBZ|H2H|LIVE|BANK/i.test(e.name))
      console.log(' ', e.name, '=', e.value || 'secret:' + JSON.stringify(e.valueFrom || {}).slice(0, 140));
  });
  // envFrom secrets
  (c.envFrom || []).forEach(s => console.log(' envFrom:', JSON.stringify(s).slice(0, 160)));
} catch (e) { console.log('ERR', e.message.slice(0, 200)); }
