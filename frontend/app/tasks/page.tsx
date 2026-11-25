import { TaskPanel } from "@/components/TaskPanel";

export const metadata = { title: "Tasks — NAI" };

export default function TasksPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Tasks</h1>
        <p className="mt-1 text-sm text-muted">
          Explicit allow-listed tools only. Sensitive actions require a second confirmation.
        </p>
      </div>
      <TaskPanel />
    </div>
  );
}
