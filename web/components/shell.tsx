"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { api } from "@/lib/api";

export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [error, setError] = useState<string>();

  async function signOut() {
    try {
      await api("/auth/logout", { method: "POST" });
      router.push("/");
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <>
      <header className="top">
        <Link href="/systems" className="brand">Solar fault finder</Link>
        <button className="link" onClick={signOut}>Sign out</button>
      </header>
      <main className="page">
        {error && <p role="alert" className="error">{error}</p>}
        {children}
      </main>
    </>
  );
}

export function LoadState({ error, retry }: { error?: string; retry: () => void }) {
  if (!error) return <p className="muted">Loading…</p>;
  return (
    <div role="alert" className="error stack">
      <p>{error}</p>
      <button onClick={retry}>Try again</button>
    </div>
  );
}
