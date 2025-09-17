

Add the following A records in GoDaddy DNS management:

- **vault** → 4.236.240.87
- **admin** → 4.236.240.87
- **monitor** → 4.236.240.87
- **globalmesh** → 4.236.240.87
- **btc** → 4.236.240.87
- **ledger** → 4.236.240.87
- **korenow** → 4.236.240.87
- **cryptohost** → 4.236.240.87
- **payments** → 4.236.240.87
- **control** → 4.236.240.87
- **command** → 4.236.240.87
- **stripe** → 4.236.240.87
- **koretreasury** → 4.236.240.87
- **openbanking** → 4.236.240.87
- **settlement** → 4.236.240.87
- **auth** → 4.236.240.87
- **korevault** → 4.236.240.87


1. Log in to GoDaddy account
2. Go to "My Products" → "DNS" → "Manage DNS" for korenet.cloud
3. Click "Add" to create new A record
4. Set:
   - Type: A
   - Name: [subdomain name]
   - Value: 4.236.240.87
   - TTL: 600 (10 minutes)
5. Save changes
6. Wait 10-60 minutes for DNS propagation

```bash
dig +short vault.korenet.cloud
dig +short admin.korenet.cloud
dig +short monitor.korenet.cloud
dig +short globalmesh.korenet.cloud
dig +short btc.korenet.cloud
dig +short ledger.korenet.cloud
dig +short korenow.korenet.cloud
dig +short cryptohost.korenet.cloud
dig +short payments.korenet.cloud
dig +short control.korenet.cloud
dig +short command.korenet.cloud
dig +short stripe.korenet.cloud
dig +short koretreasury.korenet.cloud
dig +short openbanking.korenet.cloud
dig +short settlement.korenet.cloud
dig +short auth.korenet.cloud
dig +short korevault.korenet.cloud
```

All should return: 4.236.240.87