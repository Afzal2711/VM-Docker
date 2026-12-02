// The signed-in person's token. "Keep me signed in" stores it in localStorage so a reload or a new tab stays
// signed in; otherwise it lives in sessionStorage and ends with the browser tab.
const KEY = 'aegis.token'

let token = null
let unauthorizedHandler = null

function read(storage) {
  try { return storage.getItem(KEY) } catch { return null }
}

export const session = {
  // The stored token, if any. Called once at start-up.
  restore() {
    token = read(window.localStorage) || read(window.sessionStorage)
    return token
  },
  get token() { return token },
  save(value, remember) {
    token = value
    try {
      window.localStorage.removeItem(KEY)
      window.sessionStorage.removeItem(KEY)
      ;(remember ? window.localStorage : window.sessionStorage).setItem(KEY, value)
    } catch { /* storage is unavailable: the token stays in memory for this page */ }
  },
  clear() {
    token = null
    try { window.localStorage.removeItem(KEY); window.sessionStorage.removeItem(KEY) } catch { /* nothing stored */ }
  },
  // Called when the server rejects a token we sent (expired, or the account was suspended).
  onUnauthorized(handler) { unauthorizedHandler = handler },
  rejected() { unauthorizedHandler?.() },
}
