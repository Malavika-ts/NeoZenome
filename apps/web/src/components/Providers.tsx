"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { WorkspaceProvider } from "../context/WorkspaceContext";
import { AppShell } from "./AppShell";

export interface AuthenticatedUser {
  id: string;
  name: string | null;
  email: string;
}

export type SessionState =
  | { status: "checking" }
  | { status: "anonymous" }
  | { status: "unavailable" }
  | { status: "authenticated"; user: AuthenticatedUser };

const AuthSessionContext = createContext<SessionState>({ status: "anonymous" });

export function useAuthSession(): SessionState {
  return useContext(AuthSessionContext);
}

const PUBLIC_RESEARCH_PATHS = new Set([
  "/",
  "/discover",
  "/evaluate",
  "/compare",
  "/opportunities",
  "/research",
  "/backtest",
  "/reports",
  "/patient-match",
]);

export function Providers({
  children,
  requireAuth,
}: {
  children: React.ReactNode;
  requireAuth?: boolean;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const isPublicAuthPage = pathname === "/login" || pathname === "/register";
  const isProtectedRoute =
    requireAuth ?? (!isPublicAuthPage && !PUBLIC_RESEARCH_PATHS.has(pathname));
  const [session, setSession] = useState<SessionState>(
    isProtectedRoute ? { status: "checking" } : { status: "anonymous" },
  );
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (isPublicAuthPage) return;

    const controller = new AbortController();
    if (isProtectedRoute) {
      setSession({ status: "checking" });
    }

    async function loadSession() {
      try {
        const response = await fetch("/api/auth/session", {
          credentials: "same-origin",
          cache: "no-store",
          signal: controller.signal,
        });

        if (response.status === 401) {
          if (isProtectedRoute) {
            router.replace("/login");
          } else {
            setSession({ status: "anonymous" });
          }
          return;
        }
        if (!response.ok) {
          setSession(
            isProtectedRoute ? { status: "unavailable" } : { status: "anonymous" },
          );
          return;
        }

        const payload: unknown = await response.json();
        if (typeof payload !== "object" || payload === null) {
          setSession(
            isProtectedRoute ? { status: "unavailable" } : { status: "anonymous" },
          );
          return;
        }
        const user = (payload as Record<string, unknown>).user;
        if (typeof user !== "object" || user === null) {
          setSession(
            isProtectedRoute ? { status: "unavailable" } : { status: "anonymous" },
          );
          return;
        }

        const record = user as Record<string, unknown>;
        if (
          typeof record.id !== "string" ||
          typeof record.email !== "string" ||
          (record.name !== null && typeof record.name !== "string")
        ) {
          setSession(
            isProtectedRoute ? { status: "unavailable" } : { status: "anonymous" },
          );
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
          setSession(
            isProtectedRoute ? { status: "unavailable" } : { status: "anonymous" },
          );
        }
      }
    }

    void loadSession();
    return () => controller.abort();
  }, [isProtectedRoute, isPublicAuthPage, retry, router]);

  function retrySessionCheck() {
    setRetry((value) => value + 1);
  }

  return (
    <AuthSessionContext.Provider value={session}>
      <WorkspaceProvider>
        {isPublicAuthPage ? (
          children
        ) : session.status === "checking" && isProtectedRoute ? (
          <main
            className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-300"
            role="status"
          >
            Checking your session…
          </main>
        ) : session.status === "unavailable" && isProtectedRoute ? (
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
          <AppShell
            user={session.status === "authenticated" ? session.user : null}
          >
            {children}
          </AppShell>
        )}
      </WorkspaceProvider>
    </AuthSessionContext.Provider>
  );
}
