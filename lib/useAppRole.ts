'use client';

import { useOrganization } from '@clerk/nextjs';
import {
  getAppRole,
  PERMISSIONS,
  type AppRole,
  type OrgRole,
  type OrgType,
} from './permissions';

export interface AppRoleContext {
  isLoaded: boolean;
  role: AppRole | null;
  orgType: OrgType | null;
  orgName: string | null;
  permissions: typeof PERMISSIONS;
}

export function useAppRole(): AppRoleContext {
  const { isLoaded, organization, membership } = useOrganization();

  if (!isLoaded || !organization || !membership) {
    return {
      isLoaded,
      role: null,
      orgType: null,
      orgName: null,
      permissions: PERMISSIONS,
    };
  }

  const orgType = organization.publicMetadata?.type as OrgType | undefined;
  const orgRole = membership.role as OrgRole;
  const role = orgType ? getAppRole(orgType, orgRole) : null;

  return {
    isLoaded: true,
    role,
    orgType: orgType ?? null,
    orgName: organization.name,
    permissions: PERMISSIONS,
  };
}
