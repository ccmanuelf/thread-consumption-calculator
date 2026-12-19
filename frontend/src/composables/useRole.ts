import { ref } from 'vue'

// The four account roles every calculator shares: a Reader opens and reviews, a Creator makes
// and edits, a PowerUser also sets the values others use, an Admin can do all of it. Rates and costs are seen only
// by PowerUser and Admin; the other settings are seen by everyone and changed only by PowerUser and Admin. In solo
// mode the one user is Admin; in team mode the
// role comes from the account. The role switch (RoleSwitch.vue) only lets a sample or a demo show both views.
export type Role = 'reader' | 'creator' | 'poweruser' | 'admin'

export const roles: Role[] = ['reader', 'creator', 'poweruser', 'admin']

export function canSeeCosts(role: Role) {
  return role === 'poweruser' || role === 'admin'
}

export function canChangeSettings(role: Role) {
  return role === 'poweruser' || role === 'admin'
}

export function canEdit(role: Role) {
  return role !== 'reader'
}

export function useRole(start: Role) {
  return { role: ref<Role>(start) }
}
