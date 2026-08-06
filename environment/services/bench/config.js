'use strict';

const fs = require('fs');

const CREDENTIALS_PATH = '/app/conf/credentials.conf';

function readEnvFile(path) {
  const out = {};
  let raw;
  try {
    raw = fs.readFileSync(path, 'utf8');
  } catch (err) {
    if (err.code === 'ENOENT') return out;
    throw err;
  }
  for (const line of raw.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eq = trimmed.indexOf('=');
    if (eq === -1) continue;
    out[trimmed.slice(0, eq).trim()] = trimmed.slice(eq + 1).trim();
  }
  return out;
}

const creds = readEnvFile(CREDENTIALS_PATH);

module.exports = {
  host: '127.0.0.1',
  port: 8787,
  benchId: 'en-bridge-7',
  apiKey: creds.BENCH_API_KEY || '',
  storePath: '/app/var/store.ndjson',
  logPath: '/app/var/requests.log',
  pidPath: '/app/var/bench.pid',
  defaultPerPage: 50,
  maxPerPage: 200,
  clientPrefix: 'HTTPie/',
  ndjsonType: 'application/x-ndjson',
};
