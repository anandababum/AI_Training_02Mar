/**
 * Performance Benchmark — Temenos Customer Creation API
 * Calls POST /party/parties 50 times and reports latency statistics.
 */

const https = require('https');
const http  = require('http');
const url   = require('url');

const PARTY_BASE  = 'http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0';
const ENDPOINT    = `${PARTY_BASE}/party/parties`;
const TOTAL_CALLS = 50;
const CONCURRENCY = 5;   // parallel requests per batch

// ── Helpers ──────────────────────────────────────────────────────────────────

function rand6() {
  return String(Math.floor(100000 + Math.random() * 900000));
}

function buildPayload(i) {
  const id          = rand6() + rand6();
  const passportNum = `P${rand6()}`.substring(0, 9).toUpperCase();
  return {
    dateOfBirth:     '1990-04-22',
    cityOfBirth:     'Abu Dhabi',
    countryOfBirth:  'AE',
    gender:          'Male',
    maritalStatus:   'Married',
    defaultLanguage: 'English',
    noOfDependents:  0,
    partyType:       'Individual',
    partyStatus:     'Prospect',
    title:           'Mr',
    firstName:       `Bench${i}`,
    middleName:      '',
    lastName:        `Run${id}`,
    nickName:        `Bench${i}`,
    nationalities:   [{ country: 'AE' }],
    citizenships:    [{ countryOfCitizenship: 'AE', endDate: '2035-12-31' }],
    residences:      [{ type: 'Residence', country: 'AE', status: 'Owner', statutoryRequirementMet: true }],
    partyIdentifiers: [{
      type:             'Passport',
      status:           'New',
      issuingAuthority: 'UAE Federal Authority',
      identifierNumber: passportNum,
      issuedDate:       '2020-01-15',
      expiryDate:       '2030-01-15',
      issuingCountry:   'AE',
      primary:          true
    }],
    addresses: [{
      communicationNature: 'Physical',
      communicationType:   'MailingAddress',
      addressType:         'Home',
      primary:             'true',
      countryCode:         'AE',
      addressFreeFormat:   [{ addressLine: 'Khalidiyah Street, Abu Dhabi, UAE' }],
      town:                'Abu Dhabi',
      countrySubdivision:  'Abu Dhabi',
      postalOrZipCode:     '00000'
    }]
  };
}

function postJSON(endpoint, body) {
  return new Promise((resolve, reject) => {
    const parsed  = url.parse(endpoint);
    const data    = JSON.stringify(body);
    const options = {
      hostname: parsed.hostname,
      port:     parsed.port || 80,
      path:     parsed.path,
      method:   'POST',
      headers: {
        'Content-Type':   'application/json',
        'Content-Length': Buffer.byteLength(data)
      }
    };
    const transport = parsed.protocol === 'https:' ? https : http;
    const req = transport.request(options, res => {
      let raw = '';
      res.on('data', chunk => raw += chunk);
      res.on('end', () => {
        try { resolve({ status: res.statusCode, body: JSON.parse(raw) }); }
        catch (_) { resolve({ status: res.statusCode, body: raw }); }
      });
    });
    req.on('error', reject);
    req.setTimeout(30000, () => { req.destroy(); reject(new Error('timeout')); });
    req.write(data);
    req.end();
  });
}

// ── Benchmark runner ──────────────────────────────────────────────────────────

async function runOne(i) {
  const payload = buildPayload(i);
  const t0      = Date.now();
  let   status  = 'ok';
  let   partyId = null;
  let   error   = null;

  try {
    const { status: httpStatus, body } = await postJSON(ENDPOINT, payload);
    const ms = Date.now() - t0;

    if (Array.isArray(body?.error)) {
      status = 'api_error';
      error  = body.error.map(e => e.message || JSON.stringify(e)).join('; ');
    } else if (httpStatus >= 400) {
      status = 'http_error';
      error  = `HTTP ${httpStatus}`;
    } else {
      partyId = body.id || body.partyId || body.customerId || null;
    }
    return { i, ms, status, partyId, error };
  } catch (err) {
    return { i, ms: Date.now() - t0, status: 'network_error', partyId: null, error: err.message };
  }
}

function percentile(sorted, p) {
  const idx = Math.ceil((p / 100) * sorted.length) - 1;
  return sorted[Math.max(0, idx)];
}

async function main() {
  console.log('═══════════════════════════════════════════════════════════════');
  console.log('  Temenos Customer Creation API — Performance Benchmark');
  console.log(`  Endpoint : ${ENDPOINT}`);
  console.log(`  Calls    : ${TOTAL_CALLS}   Concurrency: ${CONCURRENCY}`);
  console.log('═══════════════════════════════════════════════════════════════\n');

  const results = [];
  const overall_t0 = Date.now();

  // Run in batches of CONCURRENCY
  for (let batch = 0; batch < TOTAL_CALLS; batch += CONCURRENCY) {
    const indices  = [];
    for (let j = batch; j < Math.min(batch + CONCURRENCY, TOTAL_CALLS); j++) indices.push(j + 1);
    const batchResults = await Promise.all(indices.map(i => runOne(i)));

    batchResults.forEach(r => {
      results.push(r);
      const icon   = r.status === 'ok' ? '✓' : '✗';
      const pidStr = r.partyId ? `  partyId=${r.partyId}` : (r.error ? `  err=${r.error.substring(0, 60)}` : '');
      console.log(`  [${String(r.i).padStart(2, '0')}] ${icon}  ${String(r.ms).padStart(5)}ms  status=${r.status}${pidStr}`);
    });
  }

  const totalWall = Date.now() - overall_t0;

  // ── Stats ────────────────────────────────────────────────────────────────
  const latencies  = results.map(r => r.ms).sort((a, b) => a - b);
  const successful = results.filter(r => r.status === 'ok');
  const failed     = results.filter(r => r.status !== 'ok');
  const sum        = latencies.reduce((a, b) => a + b, 0);
  const mean       = Math.round(sum / latencies.length);

  const byStatus = {};
  results.forEach(r => { byStatus[r.status] = (byStatus[r.status] || 0) + 1; });

  console.log('\n═══════════════════════════════════════════════════════════════');
  console.log('  RESULTS SUMMARY');
  console.log('═══════════════════════════════════════════════════════════════');
  console.log(`  Total calls      : ${TOTAL_CALLS}`);
  console.log(`  Successful       : ${successful.length}  (${((successful.length / TOTAL_CALLS) * 100).toFixed(1)}%)`);
  console.log(`  Failed           : ${failed.length}  (${((failed.length / TOTAL_CALLS) * 100).toFixed(1)}%)`);
  console.log(`  Wall clock time  : ${(totalWall / 1000).toFixed(2)}s`);
  console.log(`  Throughput       : ${(TOTAL_CALLS / (totalWall / 1000)).toFixed(2)} req/s\n`);

  console.log('  LATENCY (ms)');
  console.log(`  ├─ Min     : ${latencies[0]}`);
  console.log(`  ├─ p25     : ${percentile(latencies, 25)}`);
  console.log(`  ├─ Median  : ${percentile(latencies, 50)}`);
  console.log(`  ├─ Mean    : ${mean}`);
  console.log(`  ├─ p75     : ${percentile(latencies, 75)}`);
  console.log(`  ├─ p90     : ${percentile(latencies, 90)}`);
  console.log(`  ├─ p95     : ${percentile(latencies, 95)}`);
  console.log(`  ├─ p99     : ${percentile(latencies, 99)}`);
  console.log(`  └─ Max     : ${latencies[latencies.length - 1]}\n`);

  console.log('  STATUS BREAKDOWN');
  Object.entries(byStatus).forEach(([s, n]) => {
    console.log(`  ├─ ${s.padEnd(16)}: ${n}`);
  });

  // ASCII histogram (10 buckets)
  console.log('\n  LATENCY HISTOGRAM');
  const min_l  = latencies[0];
  const max_l  = latencies[latencies.length - 1];
  const bWidth = Math.ceil((max_l - min_l + 1) / 10);
  const buckets = Array(10).fill(0);
  latencies.forEach(l => {
    const b = Math.min(9, Math.floor((l - min_l) / bWidth));
    buckets[b]++;
  });
  const barMax = Math.max(...buckets);
  buckets.forEach((count, b) => {
    const lo    = min_l + b * bWidth;
    const hi    = lo + bWidth - 1;
    const bar   = '█'.repeat(Math.round((count / barMax) * 30));
    const label = `${String(lo).padStart(6)}-${String(hi).padStart(6)}ms`;
    console.log(`  ${label} │${bar.padEnd(30)} ${count}`);
  });

  console.log('\n═══════════════════════════════════════════════════════════════');

  if (failed.length > 0) {
    console.log('\n  FAILED CALLS');
    failed.forEach(r => console.log(`  [${String(r.i).padStart(2, '0')}] ${r.status}: ${r.error}`));
  }

  if (successful.length > 0) {
    console.log('\n  CREATED PARTY IDs (first 10)');
    successful.slice(0, 10).forEach(r => console.log(`  [${String(r.i).padStart(2, '0')}] ${r.partyId}`));
    if (successful.length > 10) console.log(`  ... and ${successful.length - 10} more`);
  }

  console.log('');
}

main().catch(err => { console.error('Fatal:', err); process.exit(1); });
