// Derive addresses from KV m1-*-wallet secrets and compare to approved m1 holder registry.
// Never prints key material — addresses only.
const { ethers } = require('ethers');
const { execSync } = require('child_process');

const HOLDERS = [
  '0x1169C36203d27FF1E58213974A5b9B3924CfD2f8',
  '0xF4437142Ef3af8678aaba6CA884b15C114eaB4De',
  '0xa2208eE95201BEFBf7Ff1Cb36162Def1bA07CBad',
  '0x72Daff4107De07A01f5F84a6C72d91E9ed3e8E70', // economyFloat
  '0x22eb2EA3828C25Ad7AaBaC5A5b0698fa268Cb9DF',
  '0xA1773235fF53DED0192C5405CD7DC4E73f62ea27'
];

const secrets = ['m1-africa-allocation-wallet','m1-bank-vault-seeding-wallet','m1-economy-float-wallet','m1-locked-sovereign-reserve-wallet'];

(async () => {
  for (const s of secrets) {
    try {
      const val = execSync(`az keyvault secret show --vault-name koreconfigsa --name ${s} --query value -o tsv`, {stdio:['ignore','pipe','pipe']}).toString().trim();
      // try interpret as hex key
      let hex = val.replace(/^0x/i,'').trim();
      let derived = null;
      if (/^[0-9a-fA-F]{64}$/.test(hex)) {
        derived = new ethers.Wallet('0x'+hex).address;
      } else {
        console.log(s, '=> not a raw 32-byte hex key (len', val.length, ') — format unknown, cannot derive directly');
        continue;
      }
      const isHolder = HOLDERS.map(h=>h.toLowerCase()).includes(derived.toLowerCase());
      console.log(s, '=> derives to', derived, isHolder ? '*** IN APPROVED HOLDER REGISTRY ***' : '(NOT in approved holder registry)');
    } catch (e) {
      console.log(s, '=> ERROR', e.message.slice(0,120));
    }
  }
})();
