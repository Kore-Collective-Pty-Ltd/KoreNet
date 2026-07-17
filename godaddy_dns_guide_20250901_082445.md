

Add the following A records in GoDaddy DNS management:

- **vault** → 4.157.37.241
- **admin** → 4.157.37.241
- **monitor** → 4.157.37.241
- **globalmesh** → 4.157.37.241
- **btc** → 4.157.37.241
- **ledger** → 4.157.37.241
- **korenow** → 4.157.37.241
- **cryptohost** → 4.157.37.241
- **payments** → 4.157.37.241
- **control** → 4.157.37.241
- **command** → 4.157.37.241
- **stripe** → 4.157.37.241
- **koretreasury** → 4.157.37.241
- **openbanking** → 4.157.37.241
- **settlement** → 4.157.37.241
- **auth** → 4.157.37.241
- **korevault** → 4.157.37.241


1. Log in to GoDaddy account
2. Go to "My Products" → "DNS" → "Manage DNS" for korenet.cloud
3. Click "Add" to create new A record
4. Set:
   - Type: A
   - Name: [subdomain name]
   - Value: 4.157.37.241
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

All should return: 4.157.37.241
