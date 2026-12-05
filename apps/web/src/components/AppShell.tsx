"use client";

import React, { useEffect, useState } from "react";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";
import { WorkflowStepper } from "./WorkflowStepper";
import { CanonicalResolutionModal } from "./CanonicalResolutionModal";
import { HumanDecisionModal } from "./HumanDecisionModal";
import { EvidenceProvenanceModal } from "./EvidenceProvenanceModal";
import { useWorkspace } from "../context/WorkspaceContext";
import {
  subscribeColdStartStatus,
  type ColdStartStatus,
} from "../lib/api-client";

interface AuthenticatedUser {
  id: string;
  name: string | null;
  email: string;
}

export function AppShell({
  children,
  user,
}: {
  children: React.ReactNode;
  user: AuthenticatedUser;
}) {
  const {
    asset1,
    asset2,
    activeSection,
    setActiveSection,
    searchQuery,
    setSearchQuery,
    isEvidenceModalOpen,
    setIsEvidenceModalOpen,
  } = useWorkspace();
  const [coldStart, setColdStart] = useState<ColdStartStatus>({
    waking: false,
    attempt: 0,
    maxAttempts: 0,
    message: null,
  });

  useEffect(() => subscribeColdStartStatus(setColdStart), []);

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#f8fafc] text-slate-800 antialiased">
      {/* Top Application Header */}
      <Header
        user={user}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
      />

      {/* Decision Workflow Stepper (10 Steps) */}
      <WorkflowStepper />

      {/* Main Workspace Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left Navigation Sidebar (11 Evaluation Sections) */}
        <Sidebar
          activeSection={activeSection}
          onSelectSection={setActiveSection}
        />

        {/* Dynamic Route Content */}
        <main className="flex flex-1 flex-col overflow-hidden bg-[#f8fafc]">
          {coldStart.waking && coldStart.message ? (
            <div
              role="status"
              aria-live="polite"
              className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs font-medium text-amber-900"
            >
              {coldStart.message}
            </div>
          ) : null}
          {children}
        </main>
      </div>

      {/* Modal Dialogs */}
      <CanonicalResolutionModal />
      <HumanDecisionModal />
      <EvidenceProvenanceModal
        isOpen={isEvidenceModalOpen}
        onClose={() => setIsEvidenceModalOpen(false)}
        asset1={asset1}
        asset2={asset2}
      />
    </div>
  );
}
