// Static data for features without a backend API yet (settings, knowledge source documents),
// plus the regulator names and navigation used across the app. Regulations, findings, actions,
// owners, users and the audit trail all come from the backend.

// Full names of the regulators Aegis monitors.
export const regulators = {
  RBI: 'Reserve Bank of India',
  MeitY: 'Ministry of Electronics & IT',
  SEBI: 'Securities and Exchange Board of India',
  IRDAI: 'Insurance Regulatory & Development Authority',
}

export const seedJobs = [
  { name: 'Enterprise Policy Handbook v4.2', time: 'Today, 10:18', stage: 'Completed', sections: 148 },
  { name: 'Third-party Risk Standard', time: 'Today, 09:42', stage: 'Review required', sections: 31 },
  { name: 'Control Register FY 2025–26', time: 'Yesterday, 16:05', stage: 'Completed', sections: 86 },
]

export const defaultSettings = { verifyQuotes: true, routeAll: true, minConfidence: '70', mfa: true, snapshots: true, timeout: '30' }

export const officerNav = [
  ['dashboard', 'grid', 'Overview'], ['circulars', 'file', 'Regulations'], ['review', 'review', 'Review queue'],
  ['actions', 'check', 'Actions'], ['audit', 'history', 'Audit trail'],
]

export const adminNav = [
  ['sources', 'database', 'Knowledge sources'], ['regulations', 'file', 'Regulations'], ['ingestion', 'upload', 'Ingestion activity'],
  ['users', 'users', 'Users & roles'], ['settings', 'settings', 'System settings'],
]

export const actionOwnerNav = [
  ['actions', 'check', 'My actions'],
]

// The pages each role can open, keyed by the role names the interface uses.
export const navByRole = { officer: officerNav, action_owner: actionOwnerNav, admin: adminNav }
