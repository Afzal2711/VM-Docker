// Publications each regulator has posted that Aegis has not ingested yet.
// Syncing a site runs these through the same analysis as an uploaded regulation.
export const regulatorSites = [
  {
    reg: 'RBI', site: 'rbi.org.in', checked: 'Today, 09:00',
    items: [
      { title: 'Master Direction on Outsourcing of Information Technology Services', no: 'RBI/2025-26/58', type: 'Master Direction', date: '03 Jun 2025', obligations: 6, gaps: 2 },
    ],
  },
  {
    reg: 'SEBI', site: 'sebi.gov.in', checked: 'Today, 09:00',
    items: [
      { title: 'Cybersecurity and Cyber Resilience Framework for Market Infrastructure', no: 'SEBI/HO/MIRSD/2025/21', type: 'Circular', date: '04 Jun 2025', obligations: 5, gaps: 1 },
    ],
  },
  {
    reg: 'IRDAI', site: 'irdai.gov.in', checked: 'Today, 09:00',
    items: [
      { title: 'Guidelines on Outsourcing of Activities by Insurers', no: 'IRDAI/GDL/2025/19', type: 'Guidelines', date: '05 Jun 2025', obligations: 7, gaps: 2 },
    ],
  },
  {
    reg: 'MeitY', site: 'meity.gov.in', checked: 'Today, 09:00',
    items: [
      { title: 'Draft Digital Personal Data Protection Rules', no: 'MeitY/DPDP/2025/03', type: 'Guidelines', date: '05 Jun 2025', obligations: 8, gaps: 2 },
    ],
  },
]
