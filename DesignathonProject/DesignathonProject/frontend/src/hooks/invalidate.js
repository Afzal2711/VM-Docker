import { queryKeys } from '../api/queryKeys'

// Everything derived from a circular's analysis: re-fetched after uploads, re-runs, reviews and deletes.
export const ANALYSIS_KEYS = [queryKeys.circulars, queryKeys.findings, queryKeys.actions, queryKeys.audit]

export function invalidateAll(queryClient, keys = ANALYSIS_KEYS) {
  return Promise.all(keys.map(queryKey => queryClient.invalidateQueries({ queryKey })))
}
