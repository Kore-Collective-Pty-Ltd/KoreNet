// OVEX (ovex.io) ZAR->USDT acquisition path — creds already in cluster:
//   kubectl get secret ovex-credentials -n default  (OVEX-JWT-TOKEN, valid to 2027-03)
// Verified live: /api/v2/accounts (48 wallets, all 0.0), markets, usdtzar RFQ quote.
// USDT-ERC20 withdrawals enabled, fee 8 USDT, min 10.
//
// BLOCKER: account balance is zero — needs a ZAR EFT deposit to OVEX first
// (bank action, Bryan only). Once ZAR reflects, this script can quote+trade;
// trade execution endpoint still needs OTP (account has otp_enabled=true) —
// may require one manual confirm in the OVEX app.
//
// Usage:
//   node ovex-buy-usdt.js quote  <zarAmount>           -> RFQ quote for usdtzar buy
//   node ovex-buy-usdt.js balances                     -> all account balances
//   node ovex-buy-usdt.js usdt-info                    -> USDT currency/networks
const { execSync } = require('child_process');
const API = 'https://www.ovex.io/api/v2';
const H = () => ({
  Authorization: 'Bearer ' + jwt(),
  'User-Agent': 'Mozilla/5.0',
  Accept: 'application/json',
  'Content-Type': 'application/json',
});
function jwt() {
  const o = JSON.parse(execSync('kubectl get secret ovex-credentials -n default -o json', { maxBuffer: 1 << 24 }).toString());
  return Buffer.from(o.data['OVEX-JWT-TOKEN'], 'base64').toString();
}
async function get(p) {
  const r = await fetch(API + p, { headers: H() });
  const t = await r.text();
  if (!r.ok) throw new Error(`${p} -> ${r.status}: ${t.slice(0, 300)}`);
  return JSON.parse(t);
}
(async () => {
  const [cmd, a1] = process.argv.slice(2);
  if (cmd === 'balances') {
    const acc = await get('/accounts');
    const nz = acc.filter(x => parseFloat(x.balance) > 0 || parseFloat(x.locked) > 0);
    console.log('nonzero balances:', JSON.stringify(nz));
    const zar = acc.find(x => x.currency === 'zar');
    console.log('ZAR:', JSON.stringify(zar));
  } else if (cmd === 'quote') {
    const zar = a1 || '1000';
    const q = await get(`/rfq/get_quote?market=usdtzar&from_amount=${zar}&side=buy&prefunded=0`);
    console.log(JSON.stringify(q, null, 2));
  } else if (cmd === 'usdt-info') {
    console.log(JSON.stringify(await get('/currencies/usdt'), null, 2));
  } else {
    console.log('commands: balances | quote <zarAmount> | usdt-info');
  }
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
