import { promises as fs } from "node:fs";
import path from "node:path";

const RUNTIME_PATH = [".opencode", "runtime", "current-phase.json"];

type RuntimeState = {
  workflow?: string | null;
  phase?: string | null;
  task_topic?: string | null;
  prd_paths?: string[];
  execute_report_path?: string | null;
  audit_report_path?: string | null;
  diagnosis_report_path?: string | null;
  latest_blocking_issues?: string[];
  last_commit_hash?: string | null;
  allowed_next_agents?: string[];
};

async function readJson<T>(file: string): Promise<T | null> {
  try {
    const raw = await fs.readFile(file, "utf-8");
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export default async function compactionPlugin() {
  return {
    async "experimental.session.compacting"(_: { sessionID: string }, output: { context: string[]; prompt?: string }) {
      const runtimeFile = path.join(process.cwd(), ...RUNTIME_PATH);
      const runtime = await readJson<RuntimeState>(runtimeFile);
      if (!runtime || !runtime.phase || runtime.phase === "idle") return;

      const pointer = {
        workflow: runtime.workflow ?? null,
        phase: runtime.phase ?? null,
        task_topic: runtime.task_topic ?? null,
        prd_paths: runtime.prd_paths ?? [],
        execute_report_path: runtime.execute_report_path ?? null,
        audit_report_path: runtime.audit_report_path ?? null,
        diagnosis_report_path: runtime.diagnosis_report_path ?? null,
        latest_blocking_issues: runtime.latest_blocking_issues ?? [],
        last_commit_hash: runtime.last_commit_hash ?? null,
        allowed_next_agents: runtime.allowed_next_agents ?? [],
        resume_rule: [
          "Read .opencode/runtime/current-phase.json first",
          "Read the latest execute-report, audit-report, and diagnosis-report before taking the next action",
          "Do not reconstruct the old multi-phase workflow",
        ],
      };

      output.context.push(`PROJECT_PHASE_POINTER\n${JSON.stringify(pointer, null, 2)}`);
    },
  };
}
