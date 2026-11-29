// Acquire USDT on SpectroCoin and land it on the treasury multisig.
//
// Path A (preferred): POST /public/withdrawals/crypto/with-exchange
//   pay fiat balance (ZAR/USD) -> receive USDT on Ethereum (ERC20) directly
//   at the multisig. One call = convert + withdraw.
// Path B: POST /public/exchanges ZAR->USDT, then POST /public/withdrawals/crypto.
//
// Requires SC_CLIENT_ID + SC_CLIENT_SECRET (spectrocoin.com -> API keys).
// Account must hold fiat balance (EFT/card/wire deposit) covering the buy.
//
// Env: SC_CLIENT_ID, SC_CLIENT_SECRET, SC_PAY_CCY (default ZAR),
//      SC_RECEIVE_AMOUNT (USDT units, default 100000000 = 100M),
//      SC_CALLBACK_URL (required for payout-with-exchange), DRY=1 to preview.
const API = "https://spectrocoin.com/api";
const MULTISIG = "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5";
const DRY = !!process.env.DRY;

const ID = process.env.SC_CLIENT_ID, SEC = process.env.SC_CLIENT_SECRET;
const PAY_CCY = process.env.SC_PAY_CCY || "ZAR";
const RECEIVE_USDT = process.env.SC_RECEIVE_AMOUNT || "100000000";
const CALLBACK = process.env.SC_CALLBACK_URL || "https://korenet.cloud/api/sc-callback";

async function token() {
  const r = await fetch(`${API}/public/oauth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "client_credentials",
      client_id: ID, client_secret: SEC,
    }),
  });
  const d = await r.json();
  if (!d.access_token) throw new Error("auth failed: " + JSON.stringify(d).slice(0, 300));
  return d.access_token;
}

async function api(tok, method, path, body) {
  const r = await fetch(API + path, {
    method,
    headers: { Authorization: `Bearer ${tok}`, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const t = await r.text();
  let d; try { d = JSON.parse(t); } catch { d = t; }
  if (!r.ok) throw new Error(`${method} ${path} -> ${r.status}: ${t.slice(0, 500)}`);
  return d;
}

(async () => {
  if (!ID || !SEC) { console.error("set SC_CLIENT_ID + SC_CLIENT_SECRET"); process.exit(1); }
  const tok = await token();
  console.log("authenticated to SpectroCoin");

  // account wallets / balances
  const accounts = await api(tok, "GET", "/public/accounts");
  console.log("accounts:", JSON.stringify(accounts).slice(0, 1200));

  // live rate for the pair
  try {
    const rate = await api(tok, "GET", `/public/currencies/exchange-rate?from=${PAY_CCY}&to=USDT`);
    console.log("rate:", JSON.stringify(rate).slice(0, 300));
  } catch (e) { console.log("rate lookup:", e.message.slice(0, 200)); }

  // validate destination address on ETH network before committing funds
  try {
    const v = await api(tok, "POST", "/public/withdrawals/crypto/validate-address", {
      currencyCode: "USDT", networkCode: "ETH", address: MULTISIG,
    });
    console.log("address validation:", JSON.stringify(v).slice(0, 300));
  } catch (e) { console.log("address validate:", e.message.slice(0, 200)); }

  if (DRY) { console.log("DRY RUN — no order placed"); return; }

  // Path A: fiat -> USDT-ERC20 straight to multisig
  const payout = await api(tok, "POST", "/public/withdrawals/crypto/with-exchange", {
    refId: `M1-LIQUIDITY-USDT-${Date.now()}`,
    payCurrencyCode: PAY_CCY,
    receiveCurrencyCode: "USDT",
    payAmount: 0, // placeholder — set to fiat amount or compute from rate
    receiveAmount: Number(RECEIVE_USDT),
    networkCode: "ETH",
    receiverAddress: MULTISIG,
    callbackUrl: CALLBACK,
  });
  console.log("payout-with-exchange:", JSON.stringify(payout).slice(0, 800));
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
