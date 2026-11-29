"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { requestCodeAction, verifyCodeAction } from "./actions";

type Phase = "email" | "code";

export default function LoginForm() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [phase, setPhase] = useState<Phase>("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [detail, setDetail] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function handleEmailSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setDetail(null);
    setError(null);
    const fd = new FormData(e.currentTarget);
    startTransition(async () => {
      const result = await requestCodeAction({ detail: null, error: null, email: null }, fd);
      if (result.error) {
        setError(result.error);
        return;
      }
      setEmail(result.email ?? email);
      setDetail(result.detail);
      setPhase("code");
    });
  }

  function handleCodeSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const fd = new FormData(e.currentTarget);
    fd.set("email", email);
    startTransition(async () => {
      const result = await verifyCodeAction({ error: null, redirectTo: null }, fd);
      if (result.error) {
        setError(result.error);
        return;
      }
      if (result.redirectTo) {
        router.push(result.redirectTo);
        router.refresh();
      }
    });
  }

  if (phase === "email") {
    return (
      <form onSubmit={handleEmailSubmit} className="space-y-4">
        <input
          type="email"
          name="email"
          required
          placeholder="you@yourcompany.com"
          className="input"
          disabled={pending}
        />
        <button type="submit" className="btn-primary w-full" disabled={pending}>
          {pending ? "Sending…" : "Send login code"}
        </button>
        {error && <p className="text-sm text-red-400">{error}</p>}
      </form>
    );
  }

  return (
    <form onSubmit={handleCodeSubmit} className="space-y-4">
      <p className="text-sm text-white/60">
        Code sent to <span className="text-white">{email}</span>. Check your inbox.
      </p>
      <input
        type="text"
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="[0-9]{6}"
        maxLength={6}
        required
        placeholder="123456"
        className="input text-center tracking-[0.5em] text-lg"
        disabled={pending}
      />
      <button type="submit" className="btn-primary w-full" disabled={pending}>
        {pending ? "Verifying…" : "Sign in"}
      </button>
      <button
        type="button"
        onClick={() => {
          setPhase("email");
          setCode("");
          setError(null);
          setDetail(null);
        }}
        className="text-xs text-white/40 hover:text-white transition-colors w-full"
        disabled={pending}
      >
        ← Use a different email
      </button>
      {detail && <p className="text-xs text-white/40">{detail}</p>}
      {error && <p className="text-sm text-red-400">{error}</p>}
      {/* keep `code` in state in case we want to retain it later */}
      <input type="hidden" value={code} readOnly aria-hidden />
    </form>
  );
}
