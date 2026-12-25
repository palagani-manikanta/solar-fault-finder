"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { api, postJson } from "@/lib/api";

export function SignIn() {
  const router = useRouter();
  const [isNew, setIsNew] = useState(false);
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/health") // Wakes a sleeping server and database before the form is sent.
      .then(() => api("/auth/me"))
      .then(
        () => router.replace("/systems"),
        () => undefined, // Not signed in yet, so stay here.
      );
  }, [router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(undefined);
    try {
      await postJson(isNew ? "/auth/register" : "/auth/login", {
        email: form.get("email"),
        password: form.get("password"),
      });
      router.push("/systems");
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="card stack" method="post" onSubmit={submit}>
      <h2>{isNew ? "Create an account" : "Sign in"}</h2>
      <label>
        Email
        <input name="email" type="email" autoComplete="email" required />
      </label>
      <label>
        Password
        <input
          name="password"
          type="password"
          autoComplete={isNew ? "new-password" : "current-password"}
          minLength={10}
          maxLength={200}
          required
        />
        {isNew && <small>At least 10 characters.</small>}
      </label>
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={busy}>{isNew ? "Create account" : "Sign in"}</button>
      <button
        type="button"
        className="link"
        onClick={() => {
          setIsNew(!isNew);
          setError(undefined);
        }}
      >
        {isNew ? "I already have an account" : "Create an account"}
      </button>
    </form>
  );
}
