import React from 'react';
import Image from 'next/image';

export default function DashboardLayout({ children, role }: { children: React.ReactNode; role: string }) {
  return (
    <div className="flex min-h-screen w-full bg-white">
      {/* SIDEBAR */}
      <aside className="w-64 bg-[#fde7c8] p-8 flex flex-col gap-12">
        <div className="flex flex-col gap-2">
          <Image src="/logo.png" alt="Logo" width={40} height={40} />
          <h1 className="font-bold text-lg leading-tight">Phoenix Engage</h1>
          <span className="text-xs opacity-70">Clinical Matching Service</span>
        </div>

        <nav className="flex flex-col gap-6 font-semibold text-lg">
          <a href="#" className="hover:underline">
            • Home
          </a>
          <a href="#" className="hover:underline">
            • Account
          </a>
          <a href="#" className="hover:underline">
            • My Trials
          </a>
        </nav>
      </aside>

      {/* MAIN CONTENT */}
      <main className="flex-1 p-12">
        <header className="flex justify-between items-center mb-12">
          <h2 className="text-4xl font-bold">Welcome back, {role}</h2>
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 bg-gray-300 rounded-full"></div>
            <span className="font-bold">{role}</span>
          </div>
        </header>

        {children}
      </main>
    </div>
  );
}
