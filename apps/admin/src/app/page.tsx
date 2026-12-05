import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { Badge, Card } from "@ai-rxos/ui";
import {
  ADMIN_COOKIE,
  hasAdminRole,
  verifyAdminJwt,
} from "@/lib/admin-auth";

export const dynamic = "force-dynamic";

const SERVICES = [
  "auth",
  "literature",
  "kg",
  "search",
  "agents",
  "workflows",
  "reports",
  "docking",
  "ai-services",
  "knowledge-service",
];

export default async function AdminHome() {
  const token = cookies().get(ADMIN_COOKIE)?.value;
  const claims = token ? await verifyAdminJwt(token) : null;
  if (!claims || !hasAdminRole(claims)) {
    redirect("/login");
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 px-6 py-16">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Admin Console</h1>
        <form action="/api/auth/logout" method="POST">
          <button
            type="submit"
            className="rounded border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800"
          >
            Sign out
          </button>
        </form>
      </div>
      <Card title="Configured services">
        <p className="mb-3 text-sm text-slate-400">
          Inventory only; service health is not probed from this page.
        </p>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {SERVICES.map((name) => (
            <li key={name} className="flex items-center justify-between rounded border border-slate-800 px-3 py-2 text-sm">
              {name}
              <Badge variant="default">registered</Badge>
            </li>
          ))}
        </ul>
      </Card>
    </main>
  );
}
