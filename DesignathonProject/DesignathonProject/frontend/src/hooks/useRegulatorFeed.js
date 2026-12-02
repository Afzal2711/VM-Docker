import { useState } from 'react'
import { regulatorSites } from '../data/regulatorFeeds'
import { todayTimeLabel } from './mockTime'

// Mocked: Aegis does not crawl regulator websites yet. The feed lists publications to download and upload.
export function useRegulatorFeed() {
  const [feed, setFeed] = useState(regulatorSites)
  const markChecked = only => setFeed(list => list.map(site => (
    !only || site.reg === only ? { ...site, checked: todayTimeLabel() } : site
  )))
  return { feed, markChecked }
}
