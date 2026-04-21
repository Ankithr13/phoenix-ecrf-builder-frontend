'use client';

import { useEffect } from 'react';
import { useOrganization } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  const { isLoaded, organization } = useOrganization();
  const router = useRouter();

  useEffect(() => {
    if (!isLoaded) return;
    if (!organization) {
      router.replace('/login');
      return;
    }
    if (organization.publicMetadata?.type !== 'site') {
      router.replace('/login');
    }
  }, [isLoaded, organization, router]);

  if (!isLoaded || !organization || organization.publicMetadata?.type !== 'site') {
    return null;
  }

  return <>{children}</>;
}
