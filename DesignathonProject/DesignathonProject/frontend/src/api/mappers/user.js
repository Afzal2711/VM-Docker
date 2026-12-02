import { initialsOf } from '../../utils/hooks'
import { whenLabel } from './audit'

// The access roles the server knows, and the workspace each one opens.
export const ROLES = ['Compliance Officer', 'Action Owner', 'Administrator']
const ROLE_KEYS = { 'Compliance Officer': 'officer', 'Action Owner': 'action_owner', Administrator: 'admin' }

export function toUser(u) {
  return {
    id: u.id,
    name: u.name,
    email: u.email,
    role: u.role,
    // The interface role key.
    roleKey: ROLE_KEYS[u.role],
    // What the sidebar shows under the name: the job title when there is one, otherwise the access role.
    title: u.job_title || u.role,
    department: u.department,
    initials: initialsOf(u.name),
    active: u.is_active,
    status: u.status,
    last: u.last_login_at ? whenLabel(u.last_login_at) : 'Never',
  }
}
