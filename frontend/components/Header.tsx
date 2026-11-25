import Link from "next/link";
import { AdminLink } from "./AdminLink";
import { ThemeToggle } from "./ThemeToggle";

export function Header() {
  return (
    <header className="border-b border-slate-200 dark:border-slate-800">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent text-sm font-bold text-white">
            N
          </span>
          <span>NAI</span>
          <span className="hidden text-xs font-normal text-muted sm:inline">local assistant</span>
        </Link>
        <nav className="flex items-center gap-3 text-sm sm:gap-5">
          <Link href="/chat" className="hover:text-accent">Chat</Link>
          <Link href="/tasks" className="hover:text-accent">Tasks</Link>
          <AdminLink />
          <Link href="/status" className="hidden hover:text-accent sm:inline">Status</Link>
          <Link href="/settings" className="hidden hover:text-accent sm:inline">Settings</Link>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  );
}
