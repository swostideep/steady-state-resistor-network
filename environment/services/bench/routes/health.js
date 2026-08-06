'use strict';

function handle(req, res) {
  const body = '{"status":"ok"}\n';
  res.writeHead(200, { 'Content-Type': 'application/json' });
  res.end(body);
  return { status: 200, bytes: Buffer.byteLength(body) };
}

module.exports = { handle };
