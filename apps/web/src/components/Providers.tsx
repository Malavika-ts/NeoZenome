"use client";

import React, { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { WorkspaceProvider } from "../context/WorkspaceContext";
import { AppShell } from "./AppShell";

interface AuthenticatedUser {
  id: string;
  name: string | null;
  email: string;
}

type SessionState =
  | { status: "checking" }
  | { status: "unavailable" }
  | { status: "authenticated"; user: AuthenticatedUser };

export function Providers({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isPublicAuthPage = pathname === "/login" || pathname === "/register";
  const [session, setSession] = useState<SessionState>({ status: "checking" });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (isPublicAuthPage) return;

    const controller = new AbortController();
    setSession({ status: "checking" });

    async function loadSession() {
      try {
        const response = await fetch("/api/auth/session", {
          credentials: "same-origin",
          cache: "no-store",
          signal: controller.signal,
        });

        if (response.status === 401) {
          router.replace("/login");
          return;
        }
        if (!response.ok) {
          setSession({ status: "unavailable" });
          return;
        }

        const payload: unknown = await response.json();
        if (typeof payload !== "object" || payload === null) {
          setSession({ status: "unavailable" });
          return;
        }
        const user = (payload as Record<string, unknown>).user;
        if (typeof user !== "object" || user === null) {
          setSession({ status: "unavailable" });
          return;
        }

        const record = user as Record<string, unknown>;
        if (
          typeof record.id !== "string" ||
          typeof record.email !== "string" ||
          (record.name !== null && typeof record.name !== "string")
        ) {
          setSession({ status: "unavailable" });
          return;
        }

        setSession({
          status: "authenticated",
          user: {
            id: record.id,
            name: record.name,
            email: record.email,
          },
        });
      } catch {
        if (!controller.signal.aborted) {
          setSession({ status: "unavailable" });
        }
      }
    }

    void loadSession();
    return () => controller.abort();
  }, [isPublicAuthPage, retry, router]);

  function retrySessionCheck() {
    setRetry((value) => value + 1);
  }

  return (
    <WorkspaceProvider>
      {isPublicAuthPage ? (
        children
      ) : session.status === "checking" ? (
        <main
          className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-300"
          role="status"
        >
          Checking your session…
        </main>
      ) : session.status === "unavailable" ? (
        <main className="flex min-h-screen flex-col items-center justify-center gap-3 bg-slate-950 px-4 text-center text-sm text-slate-300">
          <p role="alert">
            Your session could not be verified because authentication is temporarily unavailable.
          </p>
          <button
            type="button"
            onClick={retrySessionCheck}
            className="rounded-md bg-cyan-400 px-4 py-2 font-semibold text-slate-950"
          >
            Retry
          </button>
        </main>
      ) : (
        <AppShell user={session.user}>{children}</AppShell>
      )}
    </WorkspaceProvider>
  );
}
