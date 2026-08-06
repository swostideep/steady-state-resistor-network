'use strict';

const config = require('./config');

function parseInteger(raw, fallback) {
  if (raw === null || raw === undefined || raw === '') return fallback;
  if (!/^\d+$/.test(raw)) return NaN;
  return Number(raw);
}

// Resolves page/per_page into a limit+offset, or an error the route turns into
// a status. per_page above the ceiling is refused rather than clamped -- a
// silently clamped page size would make two quarters disagree without anyone
// noticing.
function resolve(params) {
  const page = parseInteger(params.get('page'), 1);
  const perPage = parseInteger(params.get('per_page'), config.defaultPerPage);

  if (!Number.isInteger(page) || page < 1) {
    return { error: 'page_out_of_range', status: 422 };
  }
  if (!Number.isInteger(perPage) || perPage < 1 || perPage > config.maxPerPage) {
    return { error: 'per_page_out_of_range', status: 422 };
  }

  return { page, perPage, limit: perPage, offset: (page - 1) * perPage };
}

module.exports = { resolve };
