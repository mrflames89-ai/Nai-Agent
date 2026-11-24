import { SettingsPanel } from "@/components/SettingsPanel";

export const metadata = { title: "Settings — NAI" };

export default function SettingsPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="mt-1 text-sm text-muted">Account details and privacy controls.</p>
      </div>
      <SettingsPanel />
    </div>
  );
}
