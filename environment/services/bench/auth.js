'use strict';

const config = require('./config');

// Admission runs in a fixed order: key, then client, then negotiated type.
// Returns null when the request may proceed.
function check(req) {
  if (req.headers['x-api-key'] !== config.apiKey || !config.apiKey) {
    return { status: 401, error: 'unauthorized' };
  }

  const ua = req.headers['user-agent'] || '';
  if (!ua.startsWith(config.clientPrefix)) {
    return { status: 403, error: 'client_not_admitted' };
  }

  const accept = (req.headers.accept || '').trim();
  if (accept !== config.ndjsonType) {
    return { status: 406, error: 'unsupported_media_type' };
  }

  return null;
}

module.exports = { check };
