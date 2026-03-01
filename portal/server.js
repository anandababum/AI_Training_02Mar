'use strict';

const express = require('express');
const axios = require('axios');
const session = require('express-session');
const path = require('path');

const app = express();
const PORT = 7073;

// ─── Temenos API Base URLs ────────────────────────────────────────────────────
const PARTY_BASE     = 'http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0';
const DEPOSITS_BASE  = 'http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0';
const HOLDINGS_BASE  = 'http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0';
const LENDING_V650   = 'http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0';
const LENDING_V700   = 'http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v7.0.0';
const LENDING_V800   = 'http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0';

const SYSTEM_DATE = '2025-03-14';
const COMPANY_ID  = 'GB0010001';

// ─── Helpers ─────────────────────────────────────────────────────────────────
function genRef(prefix) {
  return `${prefix}${Math.floor(100000 + Math.random() * 900000)}`;
}

function genUUID6() {
  return Math.random().toString(36).substring(2, 8).toUpperCase();
}

function extractError(data) {
  if (Array.isArray(data?.error)) {
    return data.error.map(e => e.message || JSON.stringify(e)).join('; ');
  }
  if (data?.error && typeof data.error === 'string') return data.error;
  return null;
}

async function temenosCall(method, url, payload, headers = {}) {
  const defaultHeaders = { 'Content-Type': 'application/json', 'Accept': 'application/json' };
  const res = await axios({ method, url, data: payload, headers: { ...defaultHeaders, ...headers }, timeout: 90000 });
  return res.data;
}

// ─── Middleware ───────────────────────────────────────────────────────────────
app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(express.static(path.join(__dirname, 'public')));

app.use(session({
  secret: 'hdfc-temenos-secret-2025',
  resave: false,
  saveUninitialized: false,
  cookie: { secure: false, maxAge: 8 * 60 * 60 * 1000 }
}));

// ─── Auth ─────────────────────────────────────────────────────────────────────
app.post('/api/login', (req, res) => {
  const { username, password } = req.body;
  if (!username || !password) {
    return res.status(401).json({ error: 'Username and password required' });
  }
  // Temenos sandbox has no auth — accept any credentials and store session
  req.session.user = {
    username,
    displayName: username,
    loginTime: new Date().toISOString(),
    role: 'BankingOfficer'
  };
  res.json({ success: true, user: req.session.user });
});

app.post('/api/logout', (req, res) => {
  req.session.destroy(() => res.json({ success: true }));
});

app.get('/api/me', (req, res) => {
  if (!req.session.user) return res.status(401).json({ error: 'Not authenticated' });
  res.json({ user: req.session.user });
});

function requireAuth(req, res, next) {
  if (!req.session.user) return res.status(401).json({ error: 'Session expired. Please login again.' });
  next();
}

// ─── Party / Customer ─────────────────────────────────────────────────────────
app.post('/api/customers', requireAuth, async (req, res) => {
  try {
    const { firstName, lastName, dateOfBirth, gender, email, phone } = req.body;
    const uniqueId = genUUID6();
    const passportNum = `P${genUUID6()}${genUUID6()}`.substring(0, 9).toUpperCase();

    const payload = {
      dateOfBirth: dateOfBirth || '1985-06-15',
      cityOfBirth: 'Abu Dhabi',
      countryOfBirth: 'AE',
      gender: gender || 'Male',
      maritalStatus: 'Married',
      defaultLanguage: 'English',
      noOfDependents: 0,
      partyType: 'Individual',
      partyStatus: 'Prospect',
      title: gender === 'Female' ? 'Ms' : 'Mr',
      firstName: firstName || `Demo${uniqueId}`,
      middleName: '',
      lastName: lastName || `User${uniqueId}`,
      nickName: firstName || `Demo${uniqueId}`,
      nationalities: [{ country: 'AE' }],
      citizenships: [{ countryOfCitizenship: 'AE', endDate: '2035-12-31' }],
      residences: [{ type: 'Residence', country: 'AE', status: 'Owner', statutoryRequirementMet: true }],
      partyIdentifiers: [{
        type: 'Passport',
        status: 'New',
        issuingAuthority: 'UAE Federal Authority',
        identifierNumber: passportNum,
        issuedDate: '2020-01-15',
        expiryDate: '2030-01-15',
        issuingCountry: 'AE',
        primary: true
      }],
      addresses: [{
        communicationNature: 'Physical',
        communicationType: 'MailingAddress',
        addressType: 'Home',
        primary: 'true',
        countryCode: 'AE',
        addressFreeFormat: [{ addressLine: 'Khalidiyah Street, Abu Dhabi, UAE' }],
        town: 'Abu Dhabi',
        countrySubdivision: 'Abu Dhabi',
        postalOrZipCode: '00000'
      }]
    };

    if (email) {
      payload.emailAddress = [{ emailAddress: email, isPrimary: true }];
    }
    if (phone) {
      payload.phoneNumber = [{ phoneNumber: phone, isPrimary: true }];
    }

    const data = await temenosCall('POST', `${PARTY_BASE}/party/parties`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });

    const partyId = data.id || data.partyId || data.customerId;
    res.json({ partyId, name: `${payload.firstName} ${payload.lastName}`, raw: data });
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.get('/api/customers/:partyId', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${PARTY_BASE}/party/parties/${req.params.partyId}`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/customers/:partyId/arrangements', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${HOLDINGS_BASE}/holdings/parties/${req.params.partyId}/arrangements`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// ─── Accounts ─────────────────────────────────────────────────────────────────
app.post('/api/accounts/current', requireAuth, async (req, res) => {
  try {
    const { partyId, currency, accountName } = req.body;
    const quotRef = `QUOT${Date.now()}`.substring(0, 14);

    const payload = {
      parties: [{ partyId: String(partyId), partyRole: 'OWNER' }],
      accountName: accountName || `Current Account ${genUUID6()}`,
      openingDate: SYSTEM_DATE,
      productId: 'CurrentAccount',
      currency: currency || 'USD',
      quotationReference: quotRef
    };

    const data = await temenosCall('POST', `${DEPOSITS_BASE}/holdings/accounts/currentAccounts`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });

    const accountId = data.accountReference || data.accountId || data.id;
    res.json({ accountId, raw: data });
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.get('/api/accounts/:accountId', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${DEPOSITS_BASE}/holdings/accounts/${req.params.accountId}`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/accounts/:accountId/balances', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${DEPOSITS_BASE}/holdings/accounts/${req.params.accountId}/balances`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/accounts/:accountId/details', requireAuth, async (req, res) => {
  try {
    const compId = `${COMPANY_ID}-${req.params.accountId}`;
    const url = `${HOLDINGS_BASE}/holdings/accounts/${compId}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT`;
    const data = await temenosCall('GET', url);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/accounts/:accountId/transactions', requireAuth, async (req, res) => {
  try {
    const compId = `${COMPANY_ID}-${req.params.accountId}`;
    const data = await temenosCall('GET', `${HOLDINGS_BASE}/holdings/accounts/${compId}/transactions`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// ─── Payments ─────────────────────────────────────────────────────────────────
app.post('/api/accounts/:accountId/fund', requireAuth, async (req, res) => {
  try {
    const { amount } = req.body;
    const payload = {
      accountId: String(req.params.accountId),
      paymentTransactionReference: `FUND${genUUID6()}`,
      effectiveDate: SYSTEM_DATE,
      fundingAmount: String(amount),
      currency: 'USD',
      narrative: 'Initial account funding'
    };
    const data = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/funding`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });
    res.json(data);
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.post('/api/accounts/:accountId/credit', requireAuth, async (req, res) => {
  try {
    const { amount, description } = req.body;
    const payload = {
      paymentTransactionReference: `CREDIT${genUUID6()}`,
      paymentValueDate: SYSTEM_DATE,
      creditAccount: String(req.params.accountId),
      creditCurrency: 'USD',
      paymentAmount: Number(amount),
      paymentDescription: description || 'Credit transaction'
    };
    const data = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/creditAccount`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });
    res.json(data);
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.post('/api/accounts/:accountId/debit', requireAuth, async (req, res) => {
  try {
    const { amount, description } = req.body;
    const payload = {
      paymentTransactionReference: `DEBIT${genUUID6()}`,
      paymentValueDate: SYSTEM_DATE,
      debitAccount: String(req.params.accountId),
      debitCurrency: 'USD',
      paymentAmount: Number(amount),
      paymentDescription: description || 'Debit transaction'
    };
    const data = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/debitAccount`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });
    res.json(data);
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

// ─── UPI Payment ──────────────────────────────────────────────────────────────
app.post('/api/accounts/:accountId/upi', requireAuth, async (req, res) => {
  try {
    const { amount, upiId, remarks } = req.body;
    const upiTxnId = `UPI${Date.now()}${Math.floor(Math.random() * 10000)}`;
    const upiDesc = `UPI/${upiId}/${remarks || 'Payment'}/${upiTxnId}`;

    const payload = {
      paymentTransactionReference: `DEBIT${genUUID6()}`,
      paymentValueDate: SYSTEM_DATE,
      debitAccount: String(req.params.accountId),
      debitCurrency: 'USD',
      paymentAmount: Number(amount),
      paymentDescription: upiDesc
    };

    const data = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/debitAccount`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });

    res.json({ ...data, upiTransactionId: upiTxnId, upiId, amount, status: 'SUCCESS' });
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

// ─── Loans ────────────────────────────────────────────────────────────────────
app.post('/api/loans/personal', requireAuth, async (req, res) => {
  try {
    const { partyId, accountId, amount, termMonths } = req.body;
    const settlementAccount = `deposits|${COMPANY_ID}|${accountId}`;
    const term = `${termMonths || 12}M`;

    const payload = {
      header: {
        override: {
          overrideDetails: [
            { code: 'O-12005', id: 'DM.CONFIRM.DOC',               type: 'Warning',  responseCode: 'RECEIVED' },
            { code: 'O-11236', id: 'AA.SET.CUS.DIFF.FROM.ARR.CUS', type: 'Override', responseCode: 'YES' },
            { code: 'O-13755', id: 'AA.CHG.ZERO.FOR.CURR.ACT',     type: 'Override', responseCode: 'YES' },
            { code: 'O-10942', id: 'ACCT.UNAUTH.OD',               type: 'Override', responseCode: 'YES' }
          ]
        }
      },
      body: {
        partyIds: [{ partyId: String(partyId), partyRole: 'OWNER' }],
        productId: 'PERSONAL.LOAN',
        currency: 'USD',
        commitment: [{ amount: String(amount), term }],
        schedule: [{ payment: [{}, { paymentFrequency: 'e0Y e1M e0W e0D e0F' }] }],
        settlement: [{
          payout: [{ payoutSettlement: 'YES', property: [{ payoutAccount: settlementAccount }] }],
          assocSettlement: [
            { payinSettlement: 'YES', reference: [{ payinAccount: settlementAccount }] },
            { payinSettlement: 'YES', reference: [{ payinAccount: settlementAccount }] }
          ]
        }],
        penaltyint: [{ interest: [{ fixedRate: '2' }] }]
      }
    };

    const data = await temenosCall('POST', `${LENDING_V650}/holdings/loans/personalLoans`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });

    const loanId = data.id || data.arrangementId ||
      data.body?.arrangementActivity?.arrangementId ||
      data.header?.aaaId;

    res.json({ loanId, raw: data });
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.post('/api/loans/consumer', requireAuth, async (req, res) => {
  try {
    const { partyId, accountId, amount, termMonths } = req.body;
    const settlementAccount = `deposits|${COMPANY_ID}|${accountId}`;
    const term = `${termMonths || 12}M`;

    const payload = {
      header: {
        override: {
          overrideDetails: [
            { code: 'O-12005', id: 'DM.CONFIRM.DOC',               type: 'Warning',  responseCode: 'RECEIVED' },
            { code: 'O-11236', id: 'AA.SET.CUS.DIFF.FROM.ARR.CUS', type: 'Override', responseCode: 'YES' },
            { code: 'O-13755', id: 'AA.CHG.ZERO.FOR.CURR.ACT',     type: 'Override', responseCode: 'YES' },
            { code: 'O-10942', id: 'ACCT.UNAUTH.OD',               type: 'Override', responseCode: 'YES' }
          ]
        }
      },
      body: {
        partyIds: [{ partyId: String(partyId), partyRole: 'OWNER' }],
        productId: 'CONSUMER.LOAN',
        currency: 'USD',
        commitment: [{ amount: String(amount), term }],
        settlement: [{
          payout: [{ payoutSettlement: 'YES', property: [{ payoutAccount: settlementAccount }] }],
          assocSettlement: [
            { payinSettlement: 'YES', reference: [{ payinAccount: settlementAccount }] },
            { payinSettlement: 'YES', reference: [{ payinAccount: settlementAccount }] }
          ]
        }],
        penaltyint: [{ interest: [{ fixedRate: '2' }] }]
      }
    };

    const data = await temenosCall('POST', `${LENDING_V650}/holdings/loans/consumerLoans`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });

    const loanId = data.id || data.arrangementId ||
      data.body?.arrangementActivity?.arrangementId ||
      data.header?.aaaId;

    res.json({ loanId, raw: data });
  } catch (err) {
    const errMsg = extractError(err.response?.data);
    res.status(500).json({ error: errMsg || err.message });
  }
});

app.get('/api/loans/:loanId', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${LENDING_V800}/holdings/loans/${req.params.loanId}`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/loans/:loanId/schedules', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${LENDING_V800}/holdings/loans/${req.params.loanId}/schedules`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.get('/api/customers/:partyId/loan-arrangements', requireAuth, async (req, res) => {
  try {
    const data = await temenosCall('GET', `${LENDING_V700}/holdings/customers/${req.params.partyId}/arrangements`);
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// ─── Serve SPA ────────────────────────────────────────────────────────────────
// ─── Stripe Integration ───────────────────────────────────────────────────────

app.post('/api/stripe/configure', requireAuth, async (req, res) => {
  const { apiKey } = req.body;
  if (!apiKey || !apiKey.startsWith('sk_')) {
    return res.status(400).json({ error: 'Invalid key. Must start with sk_test_ or sk_live_' });
  }
  try {
    const stripe = require('stripe')(apiKey);
    await stripe.balance.retrieve();          // validates the key
    req.session.stripeKey  = apiKey;
    req.session.stripeMode = apiKey.startsWith('sk_test') ? 'TEST' : 'LIVE';
    res.json({ success: true, mode: req.session.stripeMode });
  } catch (err) {
    res.status(400).json({ error: err.message });
  }
});

app.get('/api/stripe/status', requireAuth, (req, res) => {
  res.json({ configured: !!req.session.stripeKey, mode: req.session.stripeMode || null });
});

// Charge a Stripe card and immediately credit the Temenos account
app.post('/api/stripe/charge-and-fund/:accountId', requireAuth, async (req, res) => {
  if (!req.session.stripeKey) return res.status(400).json({ error: 'Stripe not configured on this session' });
  try {
    const stripe = require('stripe')(req.session.stripeKey);
    const { amount, currency, paymentMethod, description } = req.body;
    const accountId = req.params.accountId;

    // Step 1 — create + confirm Stripe payment
    const pi = await stripe.paymentIntents.create({
      amount: Math.round(Number(amount) * 100),
      currency: currency || 'usd',
      description: description || `Fund ADCB account ${accountId}`,
      payment_method: paymentMethod || 'pm_card_visa',
      payment_method_types: ['card'],
      confirm: true
    });

    if (pi.status !== 'succeeded') {
      return res.status(400).json({ error: `Stripe payment ${pi.status}`, stripeId: pi.id });
    }

    // Step 2 — credit the Temenos account via funding API
    const fundPayload = {
      accountId: String(accountId),
      paymentTransactionReference: `STRIPE${genUUID6()}`,
      effectiveDate: SYSTEM_DATE,
      fundingAmount: String(amount),
      currency: (currency || 'usd').toUpperCase(),
      narrative: `Stripe card payment ${pi.id}`
    };
    const temenosData = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/funding`, fundPayload);
    const errMsg = extractError(temenosData);
    if (errMsg) return res.status(400).json({ error: errMsg, stripeId: pi.id, note: 'Stripe charged but Temenos credit failed' });

    res.json({ success: true, stripePaymentIntentId: pi.id, stripeStatus: pi.status, temenosResult: temenosData, amount, accountId });
  } catch (err) {
    const errMsg = extractError(err.response?.data) || err.message;
    res.status(500).json({ error: errMsg });
  }
});

// Proxy: get Temenos balance (called by Stripe portal cross-origin)
app.get('/api/public/balance/:accountId', async (req, res) => {
  try {
    const data = await temenosCall('GET', `${DEPOSITS_BASE}/holdings/accounts/${req.params.accountId}/balances`);
    res.json(data);
  } catch (err) { res.status(500).json({ error: err.message }); }
});

// Proxy: credit Temenos account (called by Stripe portal after payment)
app.post('/api/public/credit/:accountId', async (req, res) => {
  try {
    const { amount, currency, stripePaymentIntentId } = req.body;
    const payload = {
      accountId: String(req.params.accountId),
      paymentTransactionReference: `STRIPE${genUUID6()}`,
      effectiveDate: SYSTEM_DATE,
      fundingAmount: String(amount),
      currency: (currency || 'usd').toUpperCase(),
      narrative: `Stripe payment ${stripePaymentIntentId || 'manual'}`
    };
    const data = await temenosCall('POST', `${DEPOSITS_BASE}/order/payments/funding`, payload);
    const errMsg = extractError(data);
    if (errMsg) return res.status(400).json({ error: errMsg });
    res.json({ success: true, temenosResult: data });
  } catch (err) {
    const errMsg = extractError(err.response?.data) || err.message;
    res.status(500).json({ error: errMsg });
  }
});

// ─── Serve SPA ────────────────────────────────────────────────────────────────
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

// ─── Start ────────────────────────────────────────────────────────────────────
app.listen(PORT, () => {
  console.log(`\n${'='.repeat(60)}`);
  console.log(`  HDFC Bank — Temenos Composable Banking Portal`);
  console.log(`  Running at: http://localhost:${PORT}`);
  console.log(`  System Date: ${SYSTEM_DATE}`);
  console.log(`${'='.repeat(60)}\n`);
});
