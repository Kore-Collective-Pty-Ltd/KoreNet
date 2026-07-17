import React from 'react';
import { SOVEREIGN_TIER_LABEL } from '../constants/sovereignProfile';

export const SovereignTierBadge: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <span className="sovereign-tier-badge" title={SOVEREIGN_TIER_LABEL}>
    {compact ? 'Prime Infinity+++' : `Prime Infinity+++ · ${SOVEREIGN_TIER_LABEL}`}
  </span>
);
