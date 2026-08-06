'use strict';

const http = require('http');
const app = require('./app');
const config = require('./config');

const server = http.createServer(app.handler);

server.listen(config.port, config.host, () => {
  process.stdout.write(`bench service listening on ${config.host}:${config.port}\n`);
});

for (const signal of ['SIGTERM', 'SIGINT']) {
  process.on(signal, () => server.close(() => process.exit(0)));
}
