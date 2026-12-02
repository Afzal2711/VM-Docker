import { useState } from 'react'
import { seedJobs } from '../data/seed'

// Mocked: the sample indexing history on the Ingestion activity page. The real knowledge sources and their
// chunks come from the backend through useSources.
export function useKnowledgeSources() {
  const [jobs, setJobs] = useState(seedJobs)
  return { jobs, setJobs }
}
