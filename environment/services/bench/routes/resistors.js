'use strict';

const auth = require('../auth');
const config = require('../config');
const db = require('../db');
const pagination = require('../pagination');

function fail(res, status, error) {
  const body = `${JSON.stringify({ error })}\n`;
  res.writeHead(status, { 'Content-Type': 'application/json' });
  res.end(body);
  return { status, bytes: Buffer.byteLength(body) };
}

function handle(req, res, benchId, params) {
  const denied = auth.check(req);
  if (denied) return fail(res, denied.status, denied.error);

  if (!db.hasBench(benchId)) return fail(res, 404, 'unknown_bench');

  const window = pagination.resolve(params);
  if (window.error) return fail(res, window.status, window.error);

  const total = db.countRecords(benchId);
  const rows = db.recordsPage(benchId, window.limit, window.offset);

  const headers = {
    'Content-Type': config.ndjsonType,
    'X-Total-Records': String(total),
  };
  if (window.offset + rows.length < total) {
    headers['X-Next-Page'] = String(window.page + 1);
  }

  res.writeHead(200, headers);
  let bytes = 0;
  for (const row of rows) {
    const line = `${JSON.stringify({
      resistor_id: row.resistor_id,
      a: row.a,
      b: row.b,
      value: row.value,
      unit: row.unit,
      temp_k: row.temp_k,
      alpha_ppm: row.alpha_ppm,
      state: row.state,
    })}\n`;
    bytes += Buffer.byteLength(line);
    res.write(line);
  }
  res.end();
  return { status: 200, bytes };
}

module.exports = { handle };
