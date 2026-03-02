'use strict';

const express = require('express');
const session = require('express-session');
const path    = require('path');

const app  = express();
const PORT = 7074;

app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(express.static(path.join(__dirname, 'public')));
app.use(session({
  secret: 'stripe-dev-portal-secret',
  resave: false,
  saveUninitialized: false,
  cookie: { secure: false, maxAge: 8 * 60 * 60 * 1000 }
}));

// ── Auth helpers ───────────────────────────────────────────────────────────────
function getStripe(req) {
  const key = req.session.stripeKey;
  if (!key) throw new Error('No Stripe API key in session. Please login.');
  return require('stripe')(key);
}

function requireAuth(req, res, next) {
  if (!req.session.stripeKey) return res.status(401).json({ error: 'Not authenticated' });
  next();
}

function handleErr(err, res) {
  const msg  = err?.raw?.message || err?.message || 'Unknown error';
  const code = err?.raw?.code    || err?.type    || 'error';
  const status = err?.statusCode || 500;
  res.status(status).json({ error: msg, code });
}

// ── Auth endpoints ─────────────────────────────────────────────────────────────
app.post('/api/auth/connect', async (req, res) => {
  const { apiKey } = req.body;
  if (!apiKey || !apiKey.startsWith('sk_')) {
    return res.status(400).json({ error: 'Invalid key. Must start with sk_test_ or sk_live_' });
  }
  try {
    const stripe  = require('stripe')(apiKey);
    const balance = await stripe.balance.retrieve();        // validates the key
    const account = await stripe.accounts.retrieve();
    req.session.stripeKey = apiKey;
    req.session.mode = apiKey.startsWith('sk_test') ? 'TEST' : 'LIVE';
    res.json({
      success: true,
      mode: req.session.mode,
      accountId: account.id,
      country: account.country,
      currency: account.default_currency,
      available: balance.available
    });
  } catch (err) {
    handleErr(err, res);
  }
});

app.post('/api/auth/disconnect', (req, res) => {
  req.session.destroy(() => res.json({ success: true }));
});

app.get('/api/auth/status', (req, res) => {
  if (!req.session.stripeKey) return res.status(401).json({ authenticated: false });
  res.json({ authenticated: true, mode: req.session.mode });
});

// ── Balance ────────────────────────────────────────────────────────────────────
app.get('/api/balance', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const bal = await stripe.balance.retrieve();
    res.json(bal);
  } catch (err) { handleErr(err, res); }
});

// ── Customers ──────────────────────────────────────────────────────────────────
app.post('/api/customers', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { name, email, phone, description, metadata } = req.body;
    const customer = await stripe.customers.create({
      name, email, phone, description,
      metadata: metadata || {}
    });
    res.json(customer);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/customers', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.customers.list({ limit: req.query.limit || 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/customers/:id', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const customer = await stripe.customers.retrieve(req.params.id);
    res.json(customer);
  } catch (err) { handleErr(err, res); }
});

app.delete('/api/customers/:id', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const result = await stripe.customers.del(req.params.id);
    res.json(result);
  } catch (err) { handleErr(err, res); }
});

// ── Payment Intents ────────────────────────────────────────────────────────────
app.post('/api/payment-intents', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { amount, currency, customerId, description, paymentMethod } = req.body;
    const params = {
      amount: Math.round(Number(amount) * 100),   // convert to cents
      currency: currency || 'usd',
      description,
      payment_method_types: ['card'],
      ...(customerId && { customer: customerId }),
      ...(paymentMethod && { payment_method: paymentMethod, confirm: true })
    };
    const pi = await stripe.paymentIntents.create(params);
    res.json(pi);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/payment-intents', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.paymentIntents.list({ limit: req.query.limit || 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/payment-intents/:id', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const pi = await stripe.paymentIntents.retrieve(req.params.id);
    res.json(pi);
  } catch (err) { handleErr(err, res); }
});

// Confirm a payment intent (for testing)
app.post('/api/payment-intents/:id/confirm', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const pi = await stripe.paymentIntents.confirm(req.params.id, {
      payment_method: req.body.paymentMethod || 'pm_card_visa'
    });
    res.json(pi);
  } catch (err) { handleErr(err, res); }
});

// Cancel a payment intent
app.post('/api/payment-intents/:id/cancel', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const pi = await stripe.paymentIntents.cancel(req.params.id);
    res.json(pi);
  } catch (err) { handleErr(err, res); }
});

// ── Charges ────────────────────────────────────────────────────────────────────
app.get('/api/charges', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.charges.list({ limit: req.query.limit || 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Products ───────────────────────────────────────────────────────────────────
app.post('/api/products', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { name, description, images } = req.body;
    const product = await stripe.products.create({ name, description,
      ...(images && images.length && { images })
    });
    res.json(product);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/products', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.products.list({ limit: 20, active: true });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Prices ─────────────────────────────────────────────────────────────────────
app.post('/api/prices', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { productId, unitAmount, currency, interval, intervalCount } = req.body;
    const params = {
      product: productId,
      unit_amount: Math.round(Number(unitAmount) * 100),
      currency: currency || 'usd',
      ...(interval && {
        recurring: {
          interval,
          interval_count: intervalCount || 1
        }
      })
    };
    const price = await stripe.prices.create(params);
    res.json(price);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/prices', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.prices.list({ limit: 20, active: true });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Subscriptions ──────────────────────────────────────────────────────────────
app.post('/api/subscriptions', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { customerId, priceId, trialDays } = req.body;
    const params = {
      customer: customerId,
      items: [{ price: priceId }],
      payment_behavior: 'default_incomplete',
      payment_settings: { save_default_payment_method: 'on_subscription' },
      expand: ['latest_invoice.payment_intent'],
      ...(trialDays && { trial_period_days: Number(trialDays) })
    };
    const sub = await stripe.subscriptions.create(params);
    res.json(sub);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/subscriptions', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.subscriptions.list({ limit: 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

app.delete('/api/subscriptions/:id', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const result = await stripe.subscriptions.cancel(req.params.id);
    res.json(result);
  } catch (err) { handleErr(err, res); }
});

// ── Refunds ────────────────────────────────────────────────────────────────────
app.post('/api/refunds', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const { chargeId, paymentIntentId, amount, reason } = req.body;
    const params = {
      ...(chargeId && { charge: chargeId }),
      ...(paymentIntentId && { payment_intent: paymentIntentId }),
      ...(amount && { amount: Math.round(Number(amount) * 100) }),
      ...(reason && { reason })
    };
    const refund = await stripe.refunds.create(params);
    res.json(refund);
  } catch (err) { handleErr(err, res); }
});

app.get('/api/refunds', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.refunds.list({ limit: 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Events / Webhooks ──────────────────────────────────────────────────────────
app.get('/api/events', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const params = { limit: req.query.limit || 30 };
    if (req.query.type) params.type = req.query.type;
    const list = await stripe.events.list(params);
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Invoices ───────────────────────────────────────────────────────────────────
app.get('/api/invoices', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.invoices.list({ limit: 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Payouts ────────────────────────────────────────────────────────────────────
app.get('/api/payouts', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.payouts.list({ limit: 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Disputes ───────────────────────────────────────────────────────────────────
app.get('/api/disputes', requireAuth, async (req, res) => {
  try {
    const stripe = getStripe(req);
    const list = await stripe.disputes.list({ limit: 20 });
    res.json(list);
  } catch (err) { handleErr(err, res); }
});

// ── Test helpers ───────────────────────────────────────────────────────────────
// Stripe test card numbers for quick reference
app.get('/api/test-cards', requireAuth, (req, res) => {
  res.json({
    success: [
      { number: '4242424242424242', brand: 'Visa', description: 'Succeeds' },
      { number: '4000056655665556', brand: 'Visa (debit)', description: 'Succeeds' },
      { number: '5555555555554444', brand: 'Mastercard', description: 'Succeeds' },
      { number: '378282246310005',  brand: 'Amex', description: 'Succeeds' }
    ],
    declined: [
      { number: '4000000000000002', brand: 'Visa', description: 'Generic decline' },
      { number: '4000000000009995', brand: 'Visa', description: 'Insufficient funds' },
      { number: '4000000000000069', brand: 'Visa', description: 'Expired card' },
      { number: '4000000000000127', brand: 'Visa', description: 'Incorrect CVC' }
    ],
    authentication: [
      { number: '4000002500003155', brand: 'Visa', description: 'Requires 3DS auth' },
      { number: '4000002760003184', brand: 'Visa', description: '3DS2 — always authenticates' }
    ],
    paymentMethods: [
      { id: 'pm_card_visa',            description: 'Visa — succeeds' },
      { id: 'pm_card_visa_debit',      description: 'Visa debit — succeeds' },
      { id: 'pm_card_mastercard',      description: 'Mastercard — succeeds' },
      { id: 'pm_card_chargeDeclined',  description: 'Card declined' },
      { id: 'pm_card_insufficientFunds', description: 'Insufficient funds' }
    ]
  });
});

// ── Serve SPA ──────────────────────────────────────────────────────────────────
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

// ── ADCB / Temenos Integration ─────────────────────────────────────────────────
const axios       = require('axios');
const ADCB_DEPOSITS = 'http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0';
const ADCB_HOLDINGS = 'http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0';
const ADCB_SYSTEM_DATE = '2025-03-14';
const ADCB_COMPANY_ID  = 'GB0010001';

function adcbGenRef() {
  return Math.random().toString(36).substring(2, 8).toUpperCase();
}

// Fetch Temenos account balance
app.get('/api/adcb/accounts/:accountId/balance', requireAuth, async (req, res) => {
  try {
    const r = await axios.get(`${ADCB_DEPOSITS}/holdings/accounts/${req.params.accountId}/balances`,
      { headers: { 'Accept': 'application/json' }, timeout: 15000 });
    res.json(r.data);
  } catch (err) { res.status(500).json({ error: err.response?.data || err.message }); }
});

// Fetch Holdings rich account details
app.get('/api/adcb/accounts/:accountId/details', requireAuth, async (req, res) => {
  try {
    const compId = `${ADCB_COMPANY_ID}-${req.params.accountId}`;
    const url = `${ADCB_HOLDINGS}/holdings/accounts/${compId}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT`;
    const r = await axios.get(url, { headers: { 'Accept': 'application/json' }, timeout: 15000 });
    res.json(r.data);
  } catch (err) { res.status(500).json({ error: err.response?.data || err.message }); }
});

// Credit an ADCB account after a Stripe payment succeeds
app.post('/api/adcb/accounts/:accountId/credit', requireAuth, async (req, res) => {
  try {
    const { amount, currency, stripePaymentIntentId } = req.body;
    const payload = {
      accountId: String(req.params.accountId),
      paymentTransactionReference: `STRIPE${adcbGenRef()}`,
      effectiveDate: ADCB_SYSTEM_DATE,
      fundingAmount: String(amount),
      currency: (currency || 'usd').toUpperCase(),
      narrative: `Stripe payment ${stripePaymentIntentId || 'manual'}`
    };
    const r = await axios.post(`${ADCB_DEPOSITS}/order/payments/funding`, payload,
      { headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, timeout: 30000 });
    // Check for Temenos error in body
    if (Array.isArray(r.data?.error)) {
      const msg = r.data.error.map(e => e.message || JSON.stringify(e)).join('; ');
      return res.status(400).json({ error: msg });
    }
    res.json({ success: true, temenosResult: r.data });
  } catch (err) {
    const data = err.response?.data;
    if (Array.isArray(data?.error)) return res.status(400).json({ error: data.error.map(e => e.message).join('; ') });
    res.status(500).json({ error: err.message });
  }
});

// ── Serve SPA ──────────────────────────────────────────────────────────────────
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

app.listen(PORT, () => {
  console.log(`\n${'═'.repeat(60)}`);
  console.log(`  Stripe Developer Portal`);
  console.log(`  Running at: http://localhost:${PORT}`);
  console.log(`  Use your Stripe test key: sk_test_...`);
  console.log(`${'═'.repeat(60)}\n`);
});
