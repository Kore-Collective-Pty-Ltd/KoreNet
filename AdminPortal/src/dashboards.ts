import React from 'react';
import {
  DollarSign, CreditCard, TrendingUp, FileText, Lock, Landmark, Wallet, Package, Settings,
  Activity, Server, Layers, Target, BookOpen, BarChart3, Network, Globe,
  Clock, Route as RouteIcon, Hexagon, Link2 as LinkIcon, Key, CheckCircle, Zap, Award,
  Shield, TrendingDown, ArrowUpDown, Coins, User, Heart, DollarSign as ValueIcon, Smartphone,
  Zap as SwiftIcon, Circle as OneIcon
} from 'lucide-react';

export type Dashboard = {
  id: string;
  label: string;
  category: 'Finance' | 'Blockchain' | 'Security & Compliance' | 'Operations' | 'Data & Infrastructure';
  path: string;
  url: string;
  icon: React.ReactNode;
  healthCheck?: boolean;
  requiresAuth?: boolean;
  orchestrationLinks?: string[];
  useHub?: boolean;
};

export const dashboards: Dashboard[] = [
  { id: 'treasury', label: 'Treasury', category: 'Finance', path: '/dash/treasury', url: 'https://treasury.korenet.cloud', icon: React.createElement(DollarSign, { size: 18 }), useHub: true, healthCheck: true, requiresAuth: true, orchestrationLinks: ['settlement', 'ledger', 'korepayx', 'korerouter', 'bonds', 'vaults', 'korevalues', 'koreexchange'] },
  { id: 'payments', label: 'Payments', category: 'Finance', path: '/dash/payments', url: 'https://payments.korenet.cloud', icon: React.createElement(CreditCard, { size: 18 }), useHub: true, healthCheck: true, requiresAuth: true, orchestrationLinks: ['treasury', 'settlement', 'ledger', 'korepayx', 'stripe', 'wise', 'korecard', 'korerouter'] },
  { id: 'settlement', label: 'Settlement', category: 'Finance', path: '/dash/settlement', url: 'https://settlements.korenet.cloud', icon: React.createElement(TrendingUp, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['treasury', 'ledger', 'payments', 'swift'] },
  { id: 'ledger', label: 'Ledger', category: 'Finance', path: '/dash/ledger', url: 'https://ledger-dashboard.korenet.cloud', icon: React.createElement(FileText, { size: 18 }), healthCheck: true, requiresAuth: true },
  { id: 'bonds', label: 'Bonds', category: 'Finance', path: '/dash/bonds', url: 'https://bonds.korenet.cloud', icon: React.createElement(FileText, { size: 18 }) },
  { id: 'vaults', label: 'Vaults', category: 'Finance', path: '/dash/vaults', url: 'https://vaults.korenet.cloud', icon: React.createElement(Lock, { size: 18 }) },
  { id: 'escrow', label: 'Escrow', category: 'Finance', path: '/dash/escrow', url: 'https://escrow.korenet.cloud', icon: React.createElement(Landmark, { size: 18 }) },
  { id: 'stripe', label: 'Stripe', category: 'Finance', path: '/dash/stripe', url: 'https://stripe.korenet.cloud', icon: React.createElement(CreditCard, { size: 18 }) },
  { id: 'wise', label: 'Wise', category: 'Finance', path: '/dash/wise', url: 'https://wise.korenet.cloud', icon: React.createElement(LinkIcon, { size: 18 }) },
  { id: 'paylockx', label: 'PayLockX', category: 'Finance', path: '/dash/paylockx', url: 'https://paylockx.korenet.cloud', icon: React.createElement(Lock, { size: 18 }) },
  { id: 'korepayx', label: 'KorePayX', category: 'Finance', path: '/dash/korepayx', url: 'https://korepayx.korenet.cloud', icon: React.createElement(CreditCard, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['payments', 'treasury', 'korecard', 'korerouter'] },

  { id: 'crypto', label: 'Crypto', category: 'Blockchain', path: '/dash/crypto', url: 'https://crypto.korenet.cloud', icon: React.createElement(Wallet, { size: 18 }) },
  { id: 'payblockx', label: 'PayBlockX', category: 'Blockchain', path: '/dash/payblockx', url: 'https://payblockx.korenet.cloud', icon: React.createElement(Package, { size: 18 }) },
  { id: 'korechain', label: 'KoreChain', category: 'Blockchain', path: '/dash/korechain', url: 'https://korechain.korenet.cloud', icon: React.createElement(Hexagon, { size: 18 }) },

  { id: 'security', label: 'Security', category: 'Security & Compliance', path: '/dash/security', url: 'https://security.korenet.cloud', icon: React.createElement(Lock, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['koreid', 'verify', 'sentinel', 'certification'] },
  { id: 'keys', label: 'Key Management', category: 'Security & Compliance', path: '/dash/keys', url: 'https://keys.korenet.cloud', icon: React.createElement(Key, { size: 18 }) },
  { id: 'verify', label: 'Verify', category: 'Security & Compliance', path: '/dash/verify', url: 'https://verify.korenet.cloud', icon: React.createElement(CheckCircle, { size: 18 }) },
  { id: 'lick', label: 'LICK', category: 'Security & Compliance', path: '/dash/lick', url: 'https://lick.korenet.cloud', icon: React.createElement(Zap, { size: 18 }) },
  { id: 'certification', label: 'Certification', category: 'Security & Compliance', path: '/dash/certification', url: 'https://certification.korenet.cloud', icon: React.createElement(Award, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['m365-certification', 'security', 'verify', 'koreid'] },
  { id: 'm365-certification', label: 'M365 Certification', category: 'Security & Compliance', path: '/dash/m365-certification', url: 'https://certification.korenet.cloud/m365', icon: React.createElement(Award, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['certification', 'security', 'korehq', 'sentinel'] },

  { id: 'orchestration', label: 'Orchestration', category: 'Operations', path: '/dash/orchestration', url: 'https://orchestration.korenet.cloud', icon: React.createElement(Layers, { size: 18 }) },
  { id: 'ops', label: 'KoreOps', category: 'Operations', path: '/dash/ops', url: 'https://ops.korenet.cloud', icon: React.createElement(Settings, { size: 18 }), useHub: true, healthCheck: true, requiresAuth: true, orchestrationLinks: ['korehq', 'orchestration', 'korenow', 'korepulse', 'sentinel', 'benjii', 'koreup', 'onekore'] },
  { id: 'monitoring', label: 'Monitoring', category: 'Operations', path: '/dash/monitoring', url: 'https://monitoring.korenet.cloud', icon: React.createElement(Activity, { size: 18 }) },
  { id: 'onboarding-bundles', label: 'Onboarding Bundles', category: 'Operations', path: '/dash/onboarding-bundles', url: '', icon: React.createElement(Package, { size: 18 }), useHub: true, requiresAuth: true },
  { id: 'onboarding-command-centre', label: 'Onboarding Command Centre', category: 'Operations', path: '/dash/onboarding-command-centre', url: '', icon: React.createElement(Activity, { size: 18 }), useHub: true, requiresAuth: true },
  { id: 'onboarding-discovery', label: 'Onboarding Discovery', category: 'Operations', path: '/dash/onboarding-discovery', url: '', icon: React.createElement(Target, { size: 18 }), useHub: true, requiresAuth: true },
  { id: 'korehq', label: 'KoreHQ', category: 'Operations', path: '/dash/korehq', url: 'https://korehq.korenet.cloud', icon: React.createElement(Server, { size: 18 }) },
  { id: 'korenow', label: 'KoreNow', category: 'Operations', path: '/dash/korenow', url: 'https://korenow.korenet.cloud', icon: React.createElement(Clock, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['orchestration', 'monitoring', 'korerouter', 'korepulse'] },
  { id: 'korerouter', label: 'KoreRouter', category: 'Operations', path: '/dash/korerouter', url: 'https://korerouter.korenet.cloud', icon: React.createElement(RouteIcon, { size: 18 }) },
  { id: 'koreoracle', label: 'KoreOracle', category: 'Operations', path: '/dash/koreoracle', url: 'https://koreoracle.korenet.cloud', icon: React.createElement(Server, { size: 18 }) },
  { id: 'quest', label: 'Quest', category: 'Operations', path: '/dash/quest', url: 'https://quest.korenet.cloud', icon: React.createElement(Target, { size: 18 }) },
  { id: 'config', label: 'Configurations', category: 'Operations', path: '/dash/config', url: 'https://config.korenet.cloud', icon: React.createElement(Settings, { size: 18 }) },

  { id: 'remember', label: 'Remember', category: 'Data & Infrastructure', path: '/dash/remember', url: 'https://remember.korenet.cloud', icon: React.createElement(BookOpen, { size: 18 }) },
  { id: 'globalmesh', label: 'GlobalMesh', category: 'Data & Infrastructure', path: '/dash/globalmesh', url: 'https://globalmesh.korenet.cloud', icon: React.createElement(Network, { size: 18 }) },
  { id: 'korenation', label: 'KoreNation', category: 'Data & Infrastructure', path: '/dash/korenation', url: 'https://korenation.korenet.cloud', icon: React.createElement(Globe, { size: 18 }) },
  { id: 'docs', label: 'Documentation', category: 'Data & Infrastructure', path: '/dash/docs', url: 'https://docs.korenet.cloud', icon: React.createElement(BookOpen, { size: 18 }) },
  { id: 'charts', label: 'Charts', category: 'Data & Infrastructure', path: '/dash/charts', url: 'https://charts.korenet.cloud', icon: React.createElement(BarChart3, { size: 18 }) },
  { id: 'rrr', label: 'RRR', category: 'Data & Infrastructure', path: '/dash/rrr', url: 'https://rrr.korenet.cloud', icon: React.createElement(Server, { size: 18 }) },
  { id: 'saharasands', label: 'Sahara Sands', category: 'Data & Infrastructure', path: '/dash/saharasands', url: 'https://saharasands.korenet.cloud', icon: React.createElement(Server, { size: 18 }) },

  { id: 'approvals', label: 'Approvals', category: 'Operations', path: '/dash/approvals', url: 'https://approvals.korenet.cloud', icon: React.createElement(CheckCircle, { size: 18 }), useHub: true, healthCheck: true, requiresAuth: true, orchestrationLinks: ['ledger', 'settlement', 'treasury', 'm365-certification'] },
  { id: 'krpt', label: 'KRPT', category: 'Blockchain', path: '/dash/krpt', url: 'https://krpt.korenet.cloud', icon: React.createElement(Coins, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['crypto', 'korechain', 'payblockx'] },
  { id: 'sentinel', label: 'Sentinel', category: 'Security & Compliance', path: '/dash/sentinel', url: 'https://sentinel.korenet.cloud', icon: React.createElement(Shield, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['security', 'monitoring', 'verify'] },
  { id: 'benjii', label: 'Benjii', category: 'Operations', path: '/dash/benjii', url: 'https://benjii.korenet.cloud', icon: React.createElement(Server, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['korehq', 'orchestration', 'monitoring'] },
  { id: 'koredex', label: 'KoreDex', category: 'Blockchain', path: '/dash/koredex', url: 'https://koredex.korenet.cloud', icon: React.createElement(ArrowUpDown, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['crypto', 'korechain', 'koreexchange'] },
  { id: 'koreup', label: 'KoreUp', category: 'Operations', path: '/dash/koreup', url: 'https://koreup.korenet.cloud', icon: React.createElement(TrendingDown, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['monitoring', 'ops', 'korehq'] },
  { id: 'koreexchange', label: 'KoreExchange', category: 'Finance', path: '/dash/koreexchange', url: 'https://koreexchange.korenet.cloud', icon: React.createElement(ArrowUpDown, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['crypto', 'koredex', 'treasury'] },
  
  { id: 'koreid', label: 'KoreID', category: 'Security & Compliance', path: '/dash/koreid', url: 'https://koreid.korenet.cloud', icon: React.createElement(User, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['security', 'verify', 'certification', 'korevalues'] },
  { id: 'korepulse', label: 'KorePulse', category: 'Operations', path: '/dash/korepulse', url: 'https://korepulse.korenet.cloud', icon: React.createElement(Heart, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['monitoring', 'ops', 'korehq', 'korenow'] },
  { id: 'korevalues', label: 'KoreValues', category: 'Finance', path: '/dash/korevalues', url: 'https://korevalues.korenet.cloud', icon: React.createElement(ValueIcon, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['treasury', 'ledger', 'bonds', 'koreexchange'] },
  { id: 'korecard', label: 'KoreCard', category: 'Finance', path: '/dash/korecard', url: 'https://korecard.korenet.cloud', icon: React.createElement(Smartphone, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['korepayx', 'payments', 'security', 'korerouter'] },
  
  { id: 'swift', label: 'SWIFT Network', category: 'Finance', path: '/dash/swift', url: 'https://swiftnet.korenet.cloud', icon: React.createElement(SwiftIcon, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['payments', 'settlement', 'treasury', 'korerouter'] },
  { id: 'crossborder', label: 'Cross-Border', category: 'Finance', path: '/dash/crossborder', url: 'https://crossborder.korenet.cloud', icon: React.createElement(Globe, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['wise', 'swift', 'korerouter', 'koreexchange'] },
  { id: 'onekore', label: 'OneKore', category: 'Operations', path: '/dash/onekore', url: 'https://one.korenet.cloud', icon: React.createElement(OneIcon, { size: 18 }), healthCheck: true, requiresAuth: true, orchestrationLinks: ['korehq', 'orchestration', 'monitoring', 'korenow'] },
];
