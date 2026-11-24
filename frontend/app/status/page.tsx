import { StatusPanel } from "@/components/StatusPanel";

export const metadata = { title: "Status — NAI" };

export default function StatusPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">System status</h1>
        <p className="mt-1 text-sm text-muted">Live checks against the local NAI gateway.</p>
      </div>
      <StatusPanel />
    </div>
  );
}
