export type OrgType = 'sponsor' | 'site';
export type OrgRole = 'org:admin' | 'org:member';
export type AppRole = 'sponsor' | 'sponsor_reviewer' | 'site_lead' | 'site_staff';

export function getAppRole(orgType: OrgType, orgRole: OrgRole): AppRole {
  if (orgType === 'sponsor') {
    return orgRole === 'org:admin' ? 'sponsor' : 'sponsor_reviewer';
  }
  return orgRole === 'org:admin' ? 'site_lead' : 'site_staff';
}

export const ROLE_LABELS: Record<AppRole, string> = {
  sponsor: 'Sponsor',
  sponsor_reviewer: 'Sponsor Reviewer',
  site_lead: 'Site Lead',
  site_staff: 'Site Staff',
};

/** Friendly role name for the invite UI, based on org type */
export function getRoleLabel(orgType: OrgType, orgRole: OrgRole): string {
  return ROLE_LABELS[getAppRole(orgType, orgRole)];
}

export const PERMISSIONS = {
  // Member management — admins only
  canManageMembers: (role: AppRole) =>
    role === 'sponsor' || role === 'site_lead',

  // Sponsor permissions
  canApproveSites: (role: AppRole) => role === 'sponsor',
  canManageStudies: (role: AppRole) => role === 'sponsor',
  canReviewDocuments: (role: AppRole) =>
    role === 'sponsor' || role === 'sponsor_reviewer',

  // Site permissions
  canManageTasks: (role: AppRole) => role === 'site_lead',
  canCompleteTasks: (role: AppRole) =>
    role === 'site_lead' || role === 'site_staff',
  canUploadDocuments: (role: AppRole) =>
    role === 'site_lead' || role === 'site_staff',
};
