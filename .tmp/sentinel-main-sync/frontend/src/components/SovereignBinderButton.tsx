import React from 'react';
import { generateSovereignBinder, SovereignBinderOptions } from '../utils/sovereignBinder';
import './SovereignBinderButton.css';

interface SovereignBinderButtonProps extends SovereignBinderOptions {
  className?: string;
  label?: string;
}

const SovereignBinderButton: React.FC<SovereignBinderButtonProps> = ({
  className = '',
  label = 'Generate Sovereign Binder',
  ...options
}) => {
  const handleClick = () => generateSovereignBinder(options);

  return (
    <button type="button" className={`sovereign-binder-btn ${className}`.trim()} onClick={handleClick}>
      {label}
    </button>
  );
};

export default SovereignBinderButton;