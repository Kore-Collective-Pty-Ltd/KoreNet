import React from 'react';

type Props = { children: React.ReactNode; fallback?: React.ReactNode };
type State = { hasError: boolean };

export class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false };
  }
  
  static getDerivedStateFromError() { 
    return { hasError: true }; 
  }
  
  componentDidCatch(err: unknown) { 
    console.error('Dashboard error:', err); 
  }
  
  render() {
    if (this.state.hasError) {
      return this.props.fallback ?? (
        <div style={{ padding: '20px', textAlign: 'center' }}>
          <h3>Failed to load dashboard</h3>
          <p>Navigation remains available. Please try another dashboard.</p>
        </div>
      );
    }
    return this.props.children;
  }
}
