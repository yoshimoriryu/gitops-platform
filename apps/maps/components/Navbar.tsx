"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import type { Role, User } from "@/lib/types";

const NAV_LINKS: Record<Role, { label: string; href: string }[]> = {
  pm: [
    { label: "My Estimates", href: "/dashboard" },
    { label: "New Estimate", href: "/estimates/new" },
  ],
  approver: [{ label: "Inbox", href: "/approvals" }],
  admin: [{ label: "Users", href: "/admin/users" }],
};

export default function Navbar({ user }: { user: User }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function handleLogout() {
    startTransition(async () => {
      await fetch("/auth/logout", { method: "POST" });
      router.push("/login");
      router.refresh();
    });
  }

  const links = NAV_LINKS[user.role];

  return (
    <nav className="border-b border-sqe-border bg-sqe-navy/80 backdrop-blur sticky top-0 z-40">
      <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-2 sm:px-6 sm:py-0 sm:h-14 lg:px-8">
        <Link href="/" className="flex items-center gap-2 min-w-0">
          <span className="font-bold text-sm tracking-widest lowercase gradient-text">
            procal
          </span>
          <span className="hidden sm:inline text-white/20 text-xs">|</span>
          <span className="hidden sm:inline text-white/50 text-xs font-medium truncate">
            Project Cost Calculator
          </span>
        </Link>

        <div className="flex items-center gap-3 sm:gap-6 order-3 w-full sm:order-2 sm:w-auto">
          {links.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              className="text-sm text-white/60 hover:text-white transition-colors"
            >
              {l.label}
            </Link>
          ))}
        </div>

        <div className="flex items-center gap-3 order-2 sm:order-3 min-w-0">
          <span className="hidden md:inline text-xs text-white/30 truncate max-w-[160px] lg:max-w-none">
            {user.email}
          </span>
          <button
            onClick={handleLogout}
            disabled={pending}
            className="text-xs text-white/40 hover:text-white transition-colors disabled:opacity-50 whitespace-nowrap"
          >
            Sign out
          </button>
        </div>
      </div>
    </nav>
  );
}
