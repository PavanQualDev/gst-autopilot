"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { ModuleInfo } from "@/lib/types";

export default function RoadmapModulePage() {
  const params = useParams<{ module: string }>();
  const [module, setModule] = useState<ModuleInfo | null>(null);

  useEffect(() => {
    api<ModuleInfo[]>("/meta/modules").then((modules) => {
      setModule(modules.find((item) => item.key === params.module) ?? null);
    });
  }, [params.module]);

  if (!module) return <p className="text-sm text-muted">Loading module status…</p>;

  return (
    <div className="max-w-2xl space-y-3">
      <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">Phase {module.phase}</p>
      <h1 className="text-2xl font-semibold">{module.name}</h1>
      <p className="text-muted">
        This module is planned. It is not a working screen, and there is no action here that saves invoices,
        matches GSTR-2B, prepares a return, or contacts the GST portal.
      </p>
      <p className="text-sm text-muted">Status from the API: {module.status}.</p>
    </div>
  );
}
