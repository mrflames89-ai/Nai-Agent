import Link from "next/link";

const cards = [
  {
    title: "Text chat",
    body: "Send a message and receive a locally generated streamed response.",
    href: "/chat",
    status: "Active",
  },
  {
    title: "System status",
    body: "See the database, AI provider, and honest voice-engine readiness.",
    href: "/status",
    status: "Active",
  },
  {
    title: "Voice pipeline",
    body: "Whisper.cpp recognition and Sesame CSM speech generation.",
    href: "/status",
    status: "Phases 3–4",
  },
];

export default function Home() {
  return (
    <div className="space-y-12">
      <section className="max-w-3xl">
        <p className="text-sm font-medium uppercase tracking-widest text-accent">Local, modular, private</p>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight sm:text-5xl">
          Your assistant, running on your machine.
        </h1>
        <p className="mt-5 text-lg leading-relaxed text-muted">
          NAI is being built as a real local AI assistant: understand natural language,
          remember conversations, and eventually speak naturally through Sesame CSM —
          one verified milestone at a time.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link href="/chat" className="rounded-lg bg-accent px-5 py-3 font-medium text-white hover:opacity-90">
            Open chat
          </Link>
          <Link href="/register" className="rounded-lg border border-slate-300 px-5 py-3 font-medium hover:border-accent dark:border-slate-700">
            Create account
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {cards.map((card) => (
          <Link
            key={card.title}
            href={card.href}
            className="rounded-2xl border border-slate-200 bg-panel p-6 transition hover:-translate-y-0.5 hover:border-accent dark:border-slate-800"
          >
            <span className="rounded-full bg-slate-100 px-2 py-1 text-xs text-muted dark:bg-slate-800">
              {card.status}
            </span>
            <h2 className="mt-4 text-lg font-semibold">{card.title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-muted">{card.body}</p>
          </Link>
        ))}
      </section>

      <section className="rounded-2xl border border-dashed border-slate-300 p-6 text-sm text-muted dark:border-slate-700">
        <h2 className="font-semibold text-ink">Development status</h2>
        <p className="mt-2">
          Sprint 1 delivers text-based local AI. Sesame CSM is cloned and documented but
          not installed or verified; no audio generation is claimed. See the project status
          documents in the repository for the current milestone and blockers.
        </p>
      </section>
    </div>
  );
}
