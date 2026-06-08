import React from 'react';
import { SOVEREIGN_TIER_LABEL } from '../constants/sovereignProfile';

export const SovereignTierBadge: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <span className="sovereign-tier-badge" title={SOVEREIGN_TIER_LABEL}>
    {compact ? '?? Primeval Grandmaster Omega Ultra' : `?? ${SOVEREIGN_TIER_LABEL}`}
  </span>
);
