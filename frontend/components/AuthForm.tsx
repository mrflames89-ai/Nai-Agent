"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ApiError, login, register, saveToken } from "@/services/api";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "register"
          ? register({ email, password, display_name: displayName })
          : login({ email, password });
      const user = await result;
      saveToken(user.access_token);
      router.push("/chat");
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : "Unable to complete the request.",
      );
    } finally {
      setBusy(false);
    }
  }

  const isRegister = mode === "register";

  return (
    <div className="mx-auto w-full max-w-md rounded-2xl border border-slate-200 bg-panel p-8 shadow-sm dark:border-slate-800">
      <h1 className="text-2xl font-semibold">{isRegister ? "Create your account" : "Welcome back"}</h1>
      <p className="mt-2 text-sm text-muted">
        {isRegister
          ? "Accounts are stored locally on the NAI server."
          : "Sign in to continue to your conversations."}
      </p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        {isRegister && (
          <label className="block text-sm">
            <span className="mb-1 block font-medium">Display name</span>
            <input
              required
              minLength={1}
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-accent dark:border-slate-700"
            />
          </label>
        )}
        <label className="block text-sm">
          <span className="mb-1 block font-medium">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-accent dark:border-slate-700"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium">Password</span>
          <input
            type="password"
            required
            minLength={isRegister ? 12 : 1}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-accent dark:border-slate-700"
          />
          {isRegister && <span className="mt-1 block text-xs text-muted">At least 12 characters.</span>}
        </label>
        {error && (
          <p role="alert" className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-600 dark:text-red-400">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-accent px-4 py-2.5 font-medium text-white transition hover:opacity-90 disabled:opacity-50"
        >
          {busy ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
        </button>
      </form>
      <p className="mt-5 text-center text-sm text-muted">
        {isRegister ? (
          <>
            Already registered? <Link href="/login" className="text-accent">Sign in</Link>
          </>
        ) : (
          <>
            Need an account? <Link href="/register" className="text-accent">Register</Link>
          </>
        )}
      </p>
    </div>
  );
}
