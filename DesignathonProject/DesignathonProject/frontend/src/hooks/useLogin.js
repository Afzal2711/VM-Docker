import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { session } from '../api/session'
import { toUser } from '../api/mappers/user'

// Signs in with a work email and password. The server answers with a token and the account;
// the token is kept so every later request is made as this person.
export function useLogin() {
  return useMutation({
    mutationFn: async ({ email, password, remember }) => {
      const result = await api.post(endpoints.login(), { email: email.trim(), password })
      session.save(result.token, remember)
      return toUser(result.user)
    },
  })
}

// The account behind a token kept from an earlier visit.
export async function fetchCurrentUser() {
  return toUser(await api.get(endpoints.me()))
}
