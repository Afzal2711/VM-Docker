import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { invalidateAll } from './invalidate'

// Review sign-off. Leave `decision` empty to only save edits; 'rejected' needs a comment.
export function useReviewFinding() {
  const queryClient = useQueryClient()
  return useMutation({
    // The server records the decision under the signed-in reviewer's name.
    mutationFn: ({ id, decision = null, comment = null, draftText, actionText }) => api.patch(
      endpoints.findingReview(id),
      { decision, comment, draft_text: draftText ?? null, action_text: actionText ?? null },
    ),
    onSuccess: () => invalidateAll(queryClient),
  })
}
