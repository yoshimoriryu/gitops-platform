import Link from "next/link";
import { redirect } from "next/navigation";
import Footer from "@/components/Footer";
import { getOptionalUser, homePathFor } from "@/lib/auth";

export default async function RootPage() {
  const user = await getOptionalUser();
  if (user) redirect(homePathFor(user.role));

  return (
    <main className="relative min-h-screen overflow-hidden bg-sqe-navy text-white">
      <LightStreaks />

      <div className="relative z-10 flex min-h-screen flex-col">
        <TopNav />

        <section className="flex flex-1 items-center justify-center px-6 sm:px-10 lg:px-16">
          <div className="mx-auto flex w-full max-w-3xl flex-col items-center py-20 text-center lg:py-32">
            <div className="mb-10 flex items-center justify-center gap-5">
              <HexIcon>
                <ChartIcon />
              </HexIcon>
              <HexIcon>
                <ReceiptIcon />
              </HexIcon>
              <HexIcon>
                <CheckIcon />
              </HexIcon>
            </div>

            <h1 className="text-5xl font-extrabold leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl">
              <span className="gradient-text">Predicting</span>{" "}
              <span className="text-white">Project Cost</span>
              <br />
              <span className="gradient-text">Approve</span>{" "}
              <span className="text-white">to Proceed</span>
            </h1>

            <p className="mt-6 max-w-xl text-sm text-white/50 sm:text-base">
              procal is the project cost calculator behind every estimate.
              Build budgets that hold up to scrutiny, route them for approval,
              and ship with confidence.
            </p>
          </div>
        </section>

        <section
          id="features"
          className="relative border-t border-sqe-border bg-black/30 px-6 py-20 backdrop-blur sm:px-10 lg:px-16"
        >
          <div className="mx-auto max-w-6xl">
            <p className="text-xs font-semibold uppercase tracking-[0.25em] text-white/40">
              How it works
            </p>
            <h2 className="mt-3 text-3xl font-bold sm:text-4xl">
              Three steps from idea to <span className="gradient-text">approved budget</span>
            </h2>

            <div className="mt-12 grid gap-6 md:grid-cols-3">
              <FeatureCard
                step="01"
                title="Estimate"
                body="PMs draft project costs from a shared rate catalog with built-in multipliers."
                icon={<ChartIcon />}
              />
              <FeatureCard
                step="02"
                title="Submit"
                body="Route the draft to an approver. They get an email with a one-click review link."
                icon={<ReceiptIcon />}
              />
              <FeatureCard
                step="03"
                title="Approve"
                body="Approvers decide with full audit trail. PMs ship with a budget that is signed off."
                icon={<CheckIcon />}
              />
            </div>
          </div>
        </section>

        <Footer />
      </div>
    </main>
  );
}

function TopNav() {
  return (
    <header className="px-6 py-6 sm:px-10 lg:px-16">
      <div className="flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2">
          <span className="text-2xl font-extrabold lowercase tracking-tight gradient-text">
            procal
          </span>
          <span className="hidden text-xs font-medium text-white/40 sm:inline">
            Project Cost Calculator
          </span>
        </Link>

        <nav className="flex items-center gap-4 text-sm text-white/70 md:gap-8">
          <a href="#features" className="transition-colors hover:text-white">
            Features
          </a>
          <Link
            href="/login"
            className="rounded-full border border-white/15 px-4 py-1.5 text-sm font-medium transition-colors hover:border-white/40 hover:bg-white/5"
          >
            Sign in
          </Link>
        </nav>
      </div>
    </header>
  );
}

function FeatureCard({
  step,
  title,
  body,
  icon,
}: {
  step: string;
  title: string;
  body: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="card p-6 transition-colors hover:border-white/20">
      <div className="flex items-center gap-4">
        <HexIcon>{icon}</HexIcon>
        <span className="font-mono text-xs text-white/30">{step}</span>
      </div>
      <h3 className="mt-5 text-lg font-semibold">{title}</h3>
      <p className="mt-2 text-sm leading-relaxed text-white/50">{body}</p>
    </div>
  );
}

function HexIcon({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative grid h-16 w-16 place-items-center">
      <svg
        viewBox="0 0 100 100"
        className="absolute inset-0 h-full w-full"
        aria-hidden
      >
        <defs>
          <linearGradient id="hex-stroke" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#C060E0" />
            <stop offset="100%" stopColor="#5B8DF5" />
          </linearGradient>
        </defs>
        <polygon
          points="50,4 92,28 92,72 50,96 8,72 8,28"
          fill="none"
          stroke="url(#hex-stroke)"
          strokeWidth="1.5"
          opacity="0.7"
        />
      </svg>
      <div className="relative text-white/85">{children}</div>
    </div>
  );
}

function ChartIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
      <path
        d="M4 19h16M6 16l4-5 3 3 5-7"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="18" cy="7" r="1.2" fill="currentColor" />
    </svg>
  );
}

function ReceiptIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
      <path
        d="M6 3h12v18l-3-2-3 2-3-2-3 2V3z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path
        d="M9 8h6M9 12h6M9 16h4"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.6" />
      <path
        d="M8 12.5l2.5 2.5L16 9.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function LightStreaks() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="absolute -top-40 left-1/2 h-[700px] w-[700px] -translate-x-1/2 rounded-full bg-sqe-purple/20 blur-[140px]" />
      <div className="absolute -bottom-60 left-1/2 h-[600px] w-[600px] -translate-x-1/2 rounded-full bg-sqe-blue/15 blur-[160px]" />
    </div>
  );
}
