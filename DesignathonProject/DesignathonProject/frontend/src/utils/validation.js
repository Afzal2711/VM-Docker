// A light check for "name@domain.tld": no spaces, one @, and a dot inside the domain.
export function isEmail(text) {
  const value = text.trim()
  if (!value || value.includes(' ')) return false
  const parts = value.split('@')
  if (parts.length !== 2) return false
  const [local, domain] = parts
  const dot = domain.lastIndexOf('.')
  return local.length > 0 && dot > 0 && dot < domain.length - 1
}

// "priya.nair@aegis.ai" -> "Priya Nair"
export function nameFromEmail(email) {
  return email.split('@')[0].split('.').join(' ').split('_').join(' ')
    .split(' ').filter(Boolean).map(word => word[0].toUpperCase() + word.slice(1)).join(' ')
}
