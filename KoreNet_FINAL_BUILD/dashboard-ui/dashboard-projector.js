'use strict';

const { MANIFEST } = require('../core/manifest');

/**
 * Dashboard projector.
 *
 * Projects a transaction state onto the manifest dashboard fields. The
 * projection is the canonical operator/customer/bank visibility surface and is
 * consumed by dashboard-ui/index.html.
 */
const FIELDS = MANIFEST.dashboard.fields;

function project(state) {
  const view = {};
  for (const field of FIELDS) {
    view[field] = state[field] != null ? state[field] : null;
  }
  view._projectedAt = new Date().toISOString();
  view._correlationId = state.correlationId || null;
  return view;
}

function createDashboard() {
  const projections = new Map();
  return {
    fields: FIELDS,
    update(correlationId, state) {
      const view = project({ ...state, correlationId });
      projections.set(correlationId, view);
      return view;
    },
    get: (correlationId) => projections.get(correlationId) || null,
    all: () => [...projections.values()],
  };
}

module.exports = { createDashboard, project, FIELDS };
