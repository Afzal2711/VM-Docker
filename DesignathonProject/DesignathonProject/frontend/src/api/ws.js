import { API_BASE_URL } from '../config'
import { endpoints } from './endpoints'
import { session } from './session'

const SOCKET_PROTOCOLS = { 'http:': 'ws:', 'https:': 'wss:' }
// Browsers cannot send an Authorization header on a WebSocket, so the token travels as a subprotocol
// (the server echoes back AUTH_PROTOCOL). Unlike a query parameter it never lands in access logs.
const AUTH_PROTOCOL = 'aegis.bearer'

function circularSocketUrl(circularId) {
  const url = new URL(API_BASE_URL + endpoints.circularSocket(circularId), window.location.origin)
  url.protocol = SOCKET_PROTOCOLS[url.protocol] || url.protocol
  return url.toString()
}

export function openCircularSocket(circularId) {
  return new WebSocket(circularSocketUrl(circularId), session.token ? [AUTH_PROTOCOL, session.token] : [])
}
