'use strict';

const fs = require('fs');
const config = require('./config');

let rows = null;

function load() {
  if (rows) return rows;
  rows = [];
  const raw = fs.readFileSync(config.storePath, 'utf8');
  for (const line of raw.split('\n')) {
    if (line) rows.push(JSON.parse(line));
  }
  return rows;
}

// The bench serves the calibrated set in a stable order, one resistor per line,
// including the decommissioned ones.
function records(benchId) {
  return load()
    .filter((r) => r.bench_id === benchId)
    .sort((a, b) => a.a - b.a || a.b - b.b || a.resistor_id - b.resistor_id);
}

const cache = new Map();
function recordsCached(benchId) {
  if (!cache.has(benchId)) cache.set(benchId, records(benchId));
  return cache.get(benchId);
}

function countRecords(benchId) {
  return recordsCached(benchId).length;
}

function recordsPage(benchId, limit, offset) {
  return recordsCached(benchId).slice(offset, offset + limit);
}

function hasBench(benchId) {
  return load().some((r) => r.bench_id === benchId);
}

module.exports = { countRecords, recordsPage, hasBench };
