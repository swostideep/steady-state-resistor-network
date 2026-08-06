'use strict';

const accessLog = require('./access_log');
const resistors = require('./routes/resistors');
const health = require('./routes/health');

const RESISTORS_ROUTE = /^\/v1\/benches\/([A-Za-z0-9_-]+)\/resistors$/;

function route(req, res) {
  const url = new URL(req.url, 'http://placeholder');

  if (url.pathname === '/healthz') {
    return health.handle(req, res);
  }

  const match = RESISTORS_ROUTE.exec(url.pathname);
  if (match && req.method === 'GET') {
    return resistors.handle(req, res, match[1], url.searchParams);
  }

  const body = '{"error":"not_found"}\n';
  res.writeHead(404, { 'Content-Type': 'application/json' });
  res.end(body);
  return { status: 404, bytes: Buffer.byteLength(body) };
}

function handler(req, res) {
  let result = { status: 500, bytes: 0 };
  try {
    result = route(req, res);
  } catch (err) {
    if (!res.headersSent) {
      res.writeHead(500, { 'Content-Type': 'application/json' });
      res.end('{"error":"internal"}\n');
    }
    process.stderr.write(`request failed: ${err.stack}\n`);
  } finally {
    if (req.url !== '/healthz') accessLog.record(req, result);
  }
}

module.exports = { handler };
