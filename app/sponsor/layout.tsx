'use client';

import { useEffect } from 'react';
import { useOrganization } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';

export default function SponsorLayout({ children }: { children: React.ReactNode }) {
  const { isLoaded, organization } = useOrganization();
  const router = useRouter();

  useEffect(() => {
    if (!isLoaded) return;
    if (!organization) {
      router.replace('/login');
      return;
    }
    if (organization.publicMetadata?.type !== 'sponsor') {
      router.replace('/login');
    }
  }, [isLoaded, organization, router]);

  if (!isLoaded || !organization || organization.publicMetadata?.type !== 'sponsor') {
    return null;
  }

  return <>{children}</>;
}
