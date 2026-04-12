const express = require('express');
const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());
app.use(express.raw({ type: 'application/json' }));

app.get('/health', (req, res) => res.json({ status: 'healthy', service: 'stripehook', version: '7.7.7' }));
app.get('/ready', (req, res) => res.json({ status: 'ready' }));

app.post('/webhook/stripe', (req, res) => {
  console.log('Stripe webhook received');
  res.json({ received: true });
});

app.listen(PORT, '0.0.0.0', () => console.log(`Stripehook listening on port ${PORT}`));
