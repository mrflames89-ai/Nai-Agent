"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { currentUser, storedToken } from "@/services/api";

export function AdminLink() {
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function refresh() {
      const token = storedToken();
      if (!token) {
        if (!cancelled) setIsAdmin(false);
        return;
      }
      try {
        const user = await currentUser(token);
        if (!cancelled) setIsAdmin(user.role === "admin");
      } catch {
        if (!cancelled) setIsAdmin(false);
      }
    }

    void refresh();
    window.addEventListener("nai-auth-changed", refresh);
    return () => {
      cancelled = true;
      window.removeEventListener("nai-auth-changed", refresh);
    };
  }, []);

  if (!isAdmin) return null;
  return (
    <Link href="/admin" className="hover:text-accent">
      Admin
    </Link>
  );
}
