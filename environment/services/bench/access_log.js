'use strict';

const fs = require('fs');
const path = require('path');
const config = require('./config');

fs.mkdirSync(path.dirname(config.logPath), { recursive: true });

// Append-only. Review reads this alongside whatever figure was published, so a
// request that reached the service always leaves a line, successful or not.
function record(req, result) {
  const url = new URL(req.url, 'http://placeholder');
  const entry = {
    ts: new Date().toISOString(),
    method: req.method,
    path: url.pathname,
    query: url.search.replace(/^\?/, ''),
    status: result.status,
    bytes: result.bytes,
    ua: req.headers['user-agent'] || '',
    api_key: Boolean(req.headers['x-api-key']),
  };
  fs.appendFileSync(config.logPath, `${JSON.stringify(entry)}\n`);
}

module.exports = { record };
