import { AdminPanel } from "@/components/AdminPanel";

export const metadata = { title: "Admin — NAI" };

export default function AdminPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Administration</h1>
        <p className="mt-1 text-sm text-muted">
          Role and session controls for this local server.
        </p>
      </div>
      <AdminPanel />
    </div>
  );
}
