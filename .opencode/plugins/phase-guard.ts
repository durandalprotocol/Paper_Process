import { promises as fs } from "node:fs";
import path from "node:path";
import { tool } from "@opencode-ai/plugin";

const RUNTIME_PATH = [".opencode", "runtime", "current-phase.json"];
const PHASES = ["idle", "executing", "auditing", "diagnosing", "done"] as const;
type Phase = (typeof PHASES)[number];

type RuntimeState = {
  workflow?: string | null;
  phase?: Phase | string | null;
  task_topic?: string | null;
  prd_paths?: string[];
  execute_report_path?: string | null;
  audit_report_path?: string | null;
  diagnosis_report_path?: string | null;
  latest_blocking_issues?: string[];
  last_commit_hash?: string | null;
  allowed_next_agents?: string[];
};

const DEFAULT_STATE: Required<RuntimeState> = {
  workflow: "idle",
  phase: "idle",
  task_topic: null,
  prd_paths: [],
  execute_report_path: null,
  audit_report_path: null,
  diagnosis_report_path: null,
  latest_blocking_issues: [],
  last_commit_hash: null,
  allowed_next_agents: ["python"],
};

function runtimeFile(directory: string) {
  return path.join(directory, ...RUNTIME_PATH);
}

async function readState(directory: string): Promise<Required<RuntimeState>> {
  try {
    const raw = await fs.readFile(runtimeFile(directory), "utf-8");
    const parsed = JSON.parse(raw) as RuntimeState;
    return normalize(parsed);
  } catch {
    return { ...DEFAULT_STATE };
  }
}

function normalize(input: RuntimeState): Required<RuntimeState> {
  const phase = PHASES.includes((input.phase ?? "idle") as Phase)
    ? ((input.phase ?? "idle") as Phase)
    : "idle";
  return {
    workflow: input.workflow ?? (phase === "idle" ? "idle" : "task_loop"),
    phase,
    task_topic: input.task_topic ?? null,
    prd_paths: Array.isArray(input.prd_paths) ? input.prd_paths : [],
    execute_report_path: input.execute_report_path ?? null,
    audit_report_path: input.audit_report_path ?? null,
    diagnosis_report_path: input.diagnosis_report_path ?? null,
    latest_blocking_issues: Array.isArray(input.latest_blocking_issues)
      ? input.latest_blocking_issues.filter((item): item is string => typeof item === "string")
      : [],
    last_commit_hash: input.last_commit_hash ?? null,
    allowed_next_agents: Array.isArray(input.allowed_next_agents)
      ? input.allowed_next_agents.filter((item): item is string => typeof item === "string")
      : ["python"],
  };
}

function defaultAllowedAgents(phase: Phase): string[] {
  switch (phase) {
    case "executing":
      return ["python", "python-execute"];
    case "auditing":
      return ["python", "python-audit"];
    case "diagnosing":
      return ["python", "python-diagnosis"];
    default:
      return ["python"];
  }
}

function allowedTransitions(current: Phase): Phase[] {
  switch (current) {
    case "idle":
      return ["executing"];
    case "executing":
      return ["auditing", "idle"];
    case "auditing":
      return ["diagnosing", "done", "idle"];
    case "diagnosing":
      return ["executing", "idle"];
    case "done":
      return ["executing", "idle"];
    default:
      return ["idle"];
  }
}

function validateTransition(current: Required<RuntimeState>, next: Required<RuntimeState>) {
  const currentPhase = current.phase as Phase;
  const nextPhase = next.phase as Phase;
  if (!allowedTransitions(currentPhase).includes(nextPhase) && currentPhase !== nextPhase) {
    throw new Error(`非法 phase 迁移: ${currentPhase} -> ${nextPhase}`);
  }
  if (nextPhase === "executing") {
    if (!next.task_topic) throw new Error("进入 executing 前必须提供 task_topic");
    if (!next.prd_paths.length) throw new Error("进入 executing 前必须提供至少一个 PRD 路径或指针");
    if (currentPhase === "diagnosing" && !next.diagnosis_report_path) {
      throw new Error("diagnosing -> executing 前必须提供 diagnosis_report_path");
    }
  }
  if (nextPhase === "auditing") {
    if (!next.execute_report_path) throw new Error("进入 auditing 前必须提供 execute_report_path");
  }
  if (nextPhase === "diagnosing") {
    if (!next.audit_report_path) throw new Error("进入 diagnosing 前必须提供 audit_report_path");
    if (next.latest_blocking_issues.length === 0) {
      throw new Error("进入 diagnosing 前必须存在 blocking issues");
    }
  }
  if (nextPhase === "done") {
    if (!next.audit_report_path) throw new Error("进入 done 前必须提供 audit_report_path");
    if (next.latest_blocking_issues.length > 0) {
      throw new Error("存在 blocking issues 时禁止进入 done");
    }
  }
}

async function writeState(directory: string, state: Required<RuntimeState>) {
  const file = runtimeFile(directory);
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, `${JSON.stringify(state, null, 2)}\n`, "utf-8");
}

export default async function phaseGuardPlugin() {
  return {
    tool: {
      phase_update: tool({
        description: "更新 execute/audit/diagnosis 闭环的最小运行态 state。",
        args: {
          workflow: tool.schema.string().nullable().optional(),
          phase: tool.schema.enum(PHASES).optional(),
          task_topic: tool.schema.string().nullable().optional(),
          prd_paths: tool.schema.array(tool.schema.string()).optional(),
          execute_report_path: tool.schema.string().nullable().optional(),
          audit_report_path: tool.schema.string().nullable().optional(),
          diagnosis_report_path: tool.schema.string().nullable().optional(),
          latest_blocking_issues: tool.schema.array(tool.schema.string()).optional(),
          last_commit_hash: tool.schema.string().nullable().optional(),
          allowed_next_agents: tool.schema.array(tool.schema.string()).optional(),
        },
        async execute(args, context) {
          const current = await readState(context.directory);
          const merged = normalize({
            ...current,
            ...Object.fromEntries(Object.entries(args).filter(([, value]) => value !== undefined)),
          });
          const next: Required<RuntimeState> = {
            ...merged,
            workflow: merged.phase === "idle" ? "idle" : merged.workflow || "task_loop",
            allowed_next_agents:
              args.allowed_next_agents !== undefined
                ? merged.allowed_next_agents
                : defaultAllowedAgents(merged.phase as Phase),
          };
          validateTransition(current, next);
          await writeState(context.directory, next);
          context.metadata({ title: "phase updated", metadata: next });
          return JSON.stringify(next, null, 2);
        },
      }),
    },
    async "experimental.chat.system.transform"(
      _: { sessionID?: string; model: unknown },
      output: { system: string[] },
    ) {
      const state = await readState(process.cwd());
      output.system.push(
        [
          "## Execute/Audit/Diagnosis Phase Guard",
          `- workflow=${state.workflow}`,
          `- phase=${state.phase}`,
          `- task_topic=${state.task_topic ?? "null"}`,
          `- execute_report_path=${state.execute_report_path ?? "null"}`,
          `- audit_report_path=${state.audit_report_path ?? "null"}`,
          `- diagnosis_report_path=${state.diagnosis_report_path ?? "null"}`,
          `- latest_blocking_issues=${state.latest_blocking_issues.length}`,
          `- last_commit_hash=${state.last_commit_hash ?? "null"}`,
          `- allowed_next_agents=${state.allowed_next_agents.join(", ") || "(none)"}`,
          "",
          "- 这是 execute/audit/diagnosis 闭环系统，不保留 scan/draft/replay/test/card 兼容流程。",
          "- execute 负责改代码、跑真实命令、commit、写 execute-report。",
          "- audit 负责严苛审查、独立运行验证、写 audit-report，并决定 blocked/pass。",
          "- diagnosis 负责在 blocked 后显式输出 dependency_graph、data_pipeline、call_chain_table、fix_order、execute_plan。",
          "- done 只能来自最新 audit-report 无阻断问题的通过结论。",
        ].join("\n"),
      );
    },
  };
}
