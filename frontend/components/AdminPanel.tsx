"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  currentUser,
  listAdminUsers,
  storedToken,
  updateAdminUser,
} from "@/services/api";
import type { AdminUser, User, UserRole } from "@/services/types";

type Draft = { role: UserRole; is_active: boolean };

export function AdminPanel() {
  const router = useRouter();
  const [viewer, setViewer] = useState<User | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const token = storedToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    let cancelled = false;
    Promise.all([currentUser(token), listAdminUsers(token)])
      .then(([profile, records]) => {
        if (cancelled) return;
        setViewer(profile);
        setUsers(records);
        setDrafts(
          Object.fromEntries(
            records.map((item) => [
              item.id,
              { role: item.role, is_active: item.is_active },
            ]),
          ),
        );
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        setError(
          cause instanceof Error ? cause.message : "Administrator access could not be verified.",
        );
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function save(user: AdminUser) {
    const token = storedToken();
    const draft = drafts[user.id];
    if (!token || !draft) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateAdminUser(token, user.id, draft);
      setUsers((items) => items.map((item) => (item.id === updated.id ? updated : item)));
      setNotice(`Updated ${updated.display_name}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Update failed.");
    } finally {
      setBusy(false);
    }
  }

  if (viewer && viewer.role !== "admin") {
    return (
      <div className="rounded-xl border border-amber-400 p-5">
        <p className="font-medium">Administrator role required.</p>
        <p className="mt-1 text-sm text-muted">
          Your account cannot view or change user roles. <Link href="/settings" className="text-accent">Return to settings</Link>.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {error && <p role="alert" className="rounded-lg border border-red-500 p-3 text-sm text-red-600">{error}</p>}
      {notice && <p role="status" className="rounded-lg border border-emerald-500 p-3 text-sm text-emerald-700">{notice}</p>}

      <section className="rounded-xl border border-slate-200 p-5 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Users</h2>
        <p className="mt-1 text-sm text-muted">
          Role and activation changes are audited by field name only. Administrators cannot modify their own account here.
        </p>
        {users.length === 0 ? (
          <p className="py-4 text-sm text-muted">No users available.</p>
        ) : (
          <div className="mt-4 divide-y divide-slate-200 dark:divide-slate-800">
            {users.map((user) => {
              const draft = drafts[user.id] ?? { role: user.role, is_active: user.is_active };
              const isSelf = user.id === viewer?.id;
              return (
                <div key={user.id} className="flex flex-wrap items-end gap-3 py-4">
                  <div className="min-w-48 flex-1">
                    <p className="font-medium">{user.display_name}</p>
                    <p className="text-xs text-muted">{user.email}</p>
                  </div>
                  <label className="text-xs">
                    <span className="mb-1 block font-medium">Role</span>
                    <select
                      aria-label={`Role for ${user.display_name}`}
                      value={draft.role}
                      disabled={busy || isSelf}
                      onChange={(event) =>
                        setDrafts((current) => ({
                          ...current,
                          [user.id]: { ...draft, role: event.target.value as UserRole },
                        }))
                      }
                      className="rounded-lg border border-slate-300 bg-transparent px-2 py-1 dark:border-slate-700 disabled:opacity-60"
                    >
                      <option value="user">user</option>
                      <option value="admin">admin</option>
                    </select>
                  </label>
                  <label className="text-xs">
                    <span className="mb-1 block font-medium">Access</span>
                    <select
                      aria-label={`Access for ${user.display_name}`}
                      value={draft.is_active ? "active" : "disabled"}
                      disabled={busy || isSelf}
                      onChange={(event) =>
                        setDrafts((current) => ({
                          ...current,
                          [user.id]: { ...draft, is_active: event.target.value === "active" },
                        }))
                      }
                      className="rounded-lg border border-slate-300 bg-transparent px-2 py-1 dark:border-slate-700 disabled:opacity-60"
                    >
                      <option value="active">active</option>
                      <option value="disabled">disabled</option>
                    </select>
                  </label>
                  <button
                    type="button"
                    onClick={() => void save(user)}
                    disabled={busy || isSelf}
                    className="rounded-lg bg-accent px-3 py-1.5 text-xs font-medium text-white disabled:opacity-60"
                  >
                    Save
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
