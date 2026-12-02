export function toOwner(o) {
  return {
    id: o.id,
    name: o.name,
    role: o.role || o.department || 'Owner',
    department: o.department,
    email: o.email,
    owns: o.owns || [],
  }
}
