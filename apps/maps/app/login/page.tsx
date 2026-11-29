import Link from "next/link";
import { redirect } from "next/navigation";
import Footer from "@/components/Footer";
import { getOptionalUser, homePathFor } from "@/lib/auth";
import LoginForm from "./LoginForm";

export default async function LoginPage() {
  const user = await getOptionalUser();
  if (user) redirect(homePathFor(user.role));
  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-sqe-navy text-white">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute -left-32 -top-32 h-[500px] w-[500px] rounded-full bg-sqe-purple/15 blur-[140px]" />
        <div className="absolute -bottom-40 -right-20 h-[500px] w-[500px] rounded-full bg-sqe-blue/15 blur-[160px]" />
      </div>

      <header className="relative z-10 px-6 py-6 sm:px-10 lg:px-16">
        <Link href="/" className="flex items-center gap-2">
          <span className="text-2xl font-extrabold lowercase tracking-tight gradient-text">
            procal
          </span>
          <span className="hidden text-xs font-medium text-white/40 sm:inline">
            Project Cost Calculator
          </span>
        </Link>
      </header>

      <main className="relative z-10 flex flex-1 items-center justify-center px-6">
        <div className="card w-full max-w-sm p-8">
          <h2 className="text-xl font-bold text-white">Sign in pleaseee</h2>
          <p className="mt-1 text-sm text-white/50">
            We&apos;ll email you a one-time login link.
          </p>

          <div className="mt-6">
            <LoginForm />
          </div>
        </div>
      </main>

      <div className="relative z-10">
        <Footer />
      </div>
    </div>
  );
}
