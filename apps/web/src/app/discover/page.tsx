"use client";

import React, { Suspense } from "react";
import { DiscoverView } from "../../components/DiscoverView";

export default function DiscoverPage() {
  return (
    <Suspense
      fallback={
        <div role="status" className="p-6 text-xs text-slate-500">
          Loading discovery workspace...
        </div>
      }
    >
      <DiscoverView />
    </Suspense>
  );
}
