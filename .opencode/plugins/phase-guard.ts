import { promises as fs } from "node:fs";
import path from "node:path";
import { tool } from "@opencode-ai/plugin";

const RUNTIME_PATH = [".opencode", "runtime", "current-phase.json"];

type RuntimeState = {
  workflow?: string | null;
  phase?: string | null;
  card_dir?: string | null;
  card_path?: string | null;
  architecture_selected?: boolean;
  selected_option?: string | null;
  ask_allowed?: boolean;
  allowed_next_agents?: string[];
  plan_locked?: boolean;
  replay_locked?: boolean;
  require_mcp_review?: boolean;
  replay_card_path?: string | null;
  regression_profile_path?: string | null;
  real_data_sources_confirmed?: boolean;
};

const FEATURE_WORKFLOW = "feature_change";
const DEBUG_WORKFLOW = "debug_fix";
const IDLE_WORKFLOW = "idle";

const DEFAULT_STATE: RuntimeState = {
  workflow: IDLE_WORKFLOW,
  phase: "idle",
  card_dir: null,
  card_path: null,
  architecture_selected: false,
  selected_option: null,
  ask_allowed: false,
  allowed_next_agents: ["python", "python-init", "python-debug-plan", "python-feature-plan"],
  plan_locked: false,
  replay_locked: false,
  require_mcp_review: false,
  replay_card_path: null,
  regression_profile_path: null,
  real_data_sources_confirmed: false,
};

const FEATURE_PHASES = new Set([
  "feature_intake",
  "feature_arch_scan",
  "feature_arch_review",
  "feature_plan_draft",
  "plan_locked",
  "replay_build",
  "replay_locked",
  "executing",
  "testing",
  "mcp_review",
  "done",
]);

const DEBUG_PHASES = new Set([
  "debug_plan",
  "executing",
  "testing",
  "mcp_review",
  "done",
]);

function runtimeFile(directory: string) {
  return path.join(directory, ...RUNTIME_PATH);
}

async function readState(directory: string): Promise<RuntimeState> {
  try {
    const raw = await fs.readFile(runtimeFile(directory), "utf-8");
    return { ...DEFAULT_STATE, ...JSON.parse(raw) } as RuntimeState;
  } catch {
    return { ...DEFAULT_STATE };
  }
}

async function writeState(directory: string, state: RuntimeState) {
  const file = runtimeFile(directory);
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, JSON.stringify(state, null, 2) + "\n", "utf-8");
}

function inferWorkflowFromPhase(phase: string | null | undefined) {
  if (!phase || phase === "idle") return null;
  if (FEATURE_PHASES.has(phase)) return FEATURE_WORKFLOW;
  if (DEBUG_PHASES.has(phase)) return DEBUG_WORKFLOW;
  return null;
}

function isPhaseAllowedForWorkflow(workflow: string | null | undefined, phase: string | null | undefined) {
  if (!phase || phase === "idle") return true;
  if (workflow === FEATURE_WORKFLOW) return FEATURE_PHASES.has(phase);
  if (workflow === DEBUG_WORKFLOW) return DEBUG_PHASES.has(phase);
  if (workflow === IDLE_WORKFLOW || workflow == null) return phase === "idle";
  return false;
}

function allowedPhaseTransitions(workflow: string | null | undefined, phase: string | null | undefined) {
  switch (workflow) {
    case FEATURE_WORKFLOW:
      switch (phase) {
        case "idle":
        case null:
        case undefined:
          return ["feature_intake"];
        case "feature_intake":
          return ["feature_arch_scan"];
        case "feature_arch_scan":
          return ["feature_arch_review"];
        case "feature_arch_review":
          return ["feature_plan_draft"];
        case "feature_plan_draft":
          return ["plan_locked"];
        case "plan_locked":
          return ["replay_build"];
        case "replay_build":
          return ["replay_locked"];
        case "replay_locked":
          return ["executing"];
        case "executing":
          return ["testing"];
        case "testing":
          return ["mcp_review", "done"];
        case "mcp_review":
          return ["done"];
        case "done":
          return [];
        default:
          return [];
      }
    case DEBUG_WORKFLOW:
      switch (phase) {
        case "idle":
        case null:
        case undefined:
          return ["debug_plan"];
        case "debug_plan":
          return ["executing"];
        case "executing":
          return ["testing"];
        case "testing":
          return ["mcp_review", "done"];
        case "mcp_review":
          return ["done"];
        case "done":
          return [];
        default:
          return [];
      }
    default:
      return phase === "idle" || phase == null ? ["feature_intake", "debug_plan"] : [];
  }
}

function requireCardPointers(state: RuntimeState, phase: string) {
  if (!state.card_dir || !state.card_path) {
    throw new Error(`${phase} 阶段要求 current-phase.json 中必须存在 card_dir 与 card_path`);
  }
}

async function listCardFiles(directory: string, state: RuntimeState) {
  if (!state.card_dir) return [] as string[];
  try {
    const target = path.join(directory, state.card_dir);
    const entries = await fs.readdir(target, { withFileTypes: true });
    const files: string[] = [];
    for (const entry of entries) {
      if (entry.isFile()) files.push(entry.name);
      if (entry.isDirectory() && entry.name === "artifacts") {
        const artifacts = await fs.readdir(path.join(target, entry.name), { withFileTypes: true });
        for (const artifact of artifacts) {
          if (artifact.isFile()) files.push(`artifacts/${artifact.name}`);
        }
      }
    }
    return files.sort();
  } catch {
    return [] as string[];
  }
}

async function fileExists(file: string | null | undefined) {
  if (!file) return false;
  try {
    await fs.access(file);
    return true;
  } catch {
    return false;
  }
}

function hasVersionedMarkdown(files: string[], prefix: string) {
  const pattern = new RegExp(`^${prefix}-v\\d+\\.md$`);
  return files.some((name) => pattern.test(name));
}

function assertRequiredFiles(files: string[], required: string[], stage: string) {
  const missing = required.filter((name) => !files.includes(name));
  if (missing.length > 0) {
    throw new Error(`${stage} 缺少必需产物: ${missing.join(", ")}`);
  }
}

async function ensureScanArtifacts(directory: string, state: RuntimeState, stage: string) {
  requireCardPointers(state, stage);
  const files = await listCardFiles(directory, state);
  if (!hasVersionedMarkdown(files, "architecture-scan")) {
    throw new Error(`${stage} 前必须存在 architecture-scan-vN.md`);
  }
  assertRequiredFiles(files, [
    "artifacts/repo-map.json",
    "artifacts/dependency-map.json",
    "artifacts/affected-files.json",
  ], stage);
  return files;
}

async function ensureReviewReady(directory: string, state: RuntimeState, stage: string) {
  const files = await ensureScanArtifacts(directory, state, stage);
  if (!state.architecture_selected || !state.selected_option) {
    throw new Error(`${stage} 前必须已确认 architecture_selected=true 且 selected_option 非空`);
  }
  if (!hasVersionedMarkdown(files, "architecture-review")) {
    throw new Error(`${stage} 前必须存在 architecture-review-vN.md`);
  }
  return files;
}

async function ensureLockedPlanArtifacts(directory: string, state: RuntimeState, stage: string) {
  requireCardPointers(state, stage);
  const files = await listCardFiles(directory, state);
  if (!hasVersionedMarkdown(files, "card")) {
    throw new Error(`${stage} 前必须存在 card-vN.md`);
  }
  assertRequiredFiles(files, ["artifacts/validation-targets.json"], stage);
  const cardExists = await fileExists(path.join(directory, state.card_path!));
  if (!cardExists) {
    throw new Error(`${stage} 前 card_path 指向的文件不存在: ${state.card_path}`);
  }
  return files;
}

async function ensureReplayArtifacts(directory: string, state: RuntimeState, stage: string) {
  requireCardPointers(state, stage);
  const files = await listCardFiles(directory, state);
  if (!hasVersionedMarkdown(files, "replay-plan")) {
    throw new Error(`${stage} 前必须存在 replay-plan-vN.md`);
  }
  if (!hasVersionedMarkdown(files, "replay-sources")) {
    throw new Error(`${stage} 前必须存在 replay-sources-vN.md`);
  }
  if (!hasVersionedMarkdown(files, "replay-report")) {
    throw new Error(`${stage} 前必须存在 replay-report-vN.md`);
  }
  assertRequiredFiles(files, ["artifacts/regression-profile.json"], stage);
  const replayCardExists = await fileExists(state.replay_card_path ? path.join(directory, state.replay_card_path) : null);
  if (!replayCardExists) {
    throw new Error(`${stage} 前 replay_card_path 必须指向当前 card 目录中的有效 replay-sources-vN.md`);
  }
  const regressionExists = await fileExists(state.regression_profile_path ? path.join(directory, state.regression_profile_path) : null);
  if (!regressionExists) {
    throw new Error(`${stage} 前 regression_profile_path 必须指向有效 artifacts/regression-profile.json`);
  }
  return files;
}

async function validatePhaseUpdate(
  current: RuntimeState,
  next: RuntimeState,
  args: Record<string, unknown>,
  directory: string,
) {
  const requestedWorkflow = args.workflow;
  const requestedPhase = args.phase;
  const targetWorkflow = next.workflow ?? inferWorkflowFromPhase(next.phase) ?? current.workflow ?? IDLE_WORKFLOW;

  if (!isPhaseAllowedForWorkflow(targetWorkflow, next.phase)) {
    throw new Error(`phase=${next.phase} 与 workflow=${targetWorkflow} 不匹配`);
  }

  if (typeof requestedWorkflow === "string" && !isPhaseAllowedForWorkflow(requestedWorkflow, next.phase)) {
    throw new Error(`workflow=${requestedWorkflow} 不允许 phase=${next.phase}`);
  }

  if (requestedWorkflow !== undefined && requestedWorkflow !== current.workflow) {
    const currentPhase = current.phase ?? "idle";
    const switchingInPlace = currentPhase !== "idle" && currentPhase !== "done" && requestedPhase === undefined;
    if (switchingInPlace) {
      throw new Error("切换 workflow 时，当前 phase 必须为 idle/done，或在同一次 phase_update 中显式推进到新 workflow 的起始 phase");
    }
  }

  if (typeof requestedPhase === "string" && requestedPhase !== current.phase) {
    const transitionWorkflow = current.workflow && current.workflow !== IDLE_WORKFLOW
      ? current.workflow
      : targetWorkflow;
    const allowed = allowedPhaseTransitions(transitionWorkflow, current.phase);
    if (!allowed.includes(requestedPhase)) {
      throw new Error(`非法 phase 跳转：workflow=${transitionWorkflow}, ${current.phase ?? "idle"} -> ${requestedPhase}; 允许值=${allowed.join(", ") || "(none)"}`);
    }
  }

  if (requestedPhase === "feature_arch_scan") {
    requireCardPointers(next, requestedPhase);
  }
  if (requestedPhase === "feature_arch_review") {
    await ensureScanArtifacts(directory, next, requestedPhase);
  }
  if (requestedPhase === "feature_plan_draft") {
    await ensureReviewReady(directory, next, requestedPhase);
  }
  if (requestedPhase === "plan_locked") {
    if (next.plan_locked !== true) {
      throw new Error("进入 plan_locked 前必须先满足 PLAN_LOCKED=true");
    }
    await ensureReviewReady(directory, next, requestedPhase);
    await ensureLockedPlanArtifacts(directory, next, requestedPhase);
  }
  if (requestedPhase === "replay_build") {
    if (next.plan_locked !== true) {
      throw new Error("进入 replay_build 前必须先满足 PLAN_LOCKED=true");
    }
    await ensureLockedPlanArtifacts(directory, next, requestedPhase);
  }
  if (requestedPhase === "replay_locked") {
    if (next.replay_locked !== true) {
      throw new Error("进入 replay_locked 前必须先满足 replay_locked=true");
    }
    if (next.real_data_sources_confirmed !== true) {
      throw new Error("进入 replay_locked 前必须确认真实数据来源已登记");
    }
    if (next.plan_locked !== true) {
      throw new Error("进入 replay_locked 前必须仍保持 PLAN_LOCKED=true");
    }
    await ensureLockedPlanArtifacts(directory, next, requestedPhase);
    await ensureReplayArtifacts(directory, next, requestedPhase);
  }
  if (requestedPhase === "executing") {
    if (next.plan_locked !== true) {
      throw new Error("进入 executing 前必须仍保持 PLAN_LOCKED=true");
    }
    if (targetWorkflow === FEATURE_WORKFLOW && next.replay_locked !== true) {
      throw new Error("feature workflow 进入 executing 前必须先满足 replay_locked=true");
    }
    await ensureLockedPlanArtifacts(directory, next, requestedPhase);
    if (targetWorkflow === FEATURE_WORKFLOW) {
      await ensureReplayArtifacts(directory, next, requestedPhase);
    }
  }
  if (requestedPhase === "testing") {
    if (next.plan_locked !== true) {
      throw new Error("进入 testing 前必须仍保持 PLAN_LOCKED=true");
    }
    await ensureLockedPlanArtifacts(directory, next, requestedPhase);
  }
}

export default async function phaseGuardPlugin() {
  return {
    tool: {
      phase_update: tool({
        description: "更新 .opencode/runtime/current-phase.json。仅写入 phase 控制面，不写业务正文；原生 delegation 由主 agent 负责。",
        args: {
          workflow: tool.schema.string().nullable().optional().describe("当前 workflow，例如 feature_change / debug_fix / idle"),
          phase: tool.schema.string().nullable().optional().describe("当前 phase，例如 feature_arch_scan / feature_plan_draft / plan_locked"),
          card_dir: tool.schema.string().nullable().optional().describe("当前 card 目录相对路径"),
          card_path: tool.schema.string().nullable().optional().describe("当前正式 card 路径"),
          architecture_selected: tool.schema.boolean().optional().describe("是否已选定架构"),
          selected_option: tool.schema.string().nullable().optional().describe("当前选中的方案，例如 option_a"),
          ask_allowed: tool.schema.boolean().optional().describe("当前是否允许 ask"),
          allowed_next_agents: tool.schema.array(tool.schema.string()).optional().describe("当前允许的下一步 agent 列表"),
          plan_locked: tool.schema.boolean().optional().describe("当前是否已 PLAN_LOCKED=true"),
          replay_locked: tool.schema.boolean().optional().describe("当前是否已 replay_locked=true"),
          require_mcp_review: tool.schema.boolean().optional().describe("当前是否需要 mcp_review"),
          replay_card_path: tool.schema.string().nullable().optional().describe("当前 replay-sources 路径"),
          regression_profile_path: tool.schema.string().nullable().optional().describe("当前 regression-profile 路径"),
          real_data_sources_confirmed: tool.schema.boolean().optional().describe("当前是否已确认真实数据来源"),
        },
        async execute(args, context) {
          const current = await readState(context.directory);
          const next: RuntimeState = {
            ...current,
            ...Object.fromEntries(Object.entries(args).filter(([, value]) => value !== undefined)),
          };
          await validatePhaseUpdate(current, next, args as Record<string, unknown>, context.directory);
          await writeState(context.directory, next);
          context.metadata({ title: "phase updated", metadata: next });
          return JSON.stringify(next, null, 2);
        },
      }),
    },
    async "experimental.chat.system.transform"(_: { sessionID?: string; model: unknown }, output: { system: string[] }) {
      const state = await readState(process.cwd());
      const nextPhases = allowedPhaseTransitions(state.workflow ?? IDLE_WORKFLOW, state.phase);
      output.system.push([
        "## Project Phase Guard",
        `- workflow=${state.workflow ?? "idle"}`,
        `- phase=${state.phase ?? "idle"}`,
        `- card_dir=${state.card_dir ?? "null"}`,
        `- card_path=${state.card_path ?? "null"}`,
        `- selected_option=${state.selected_option ?? "null"}`,
        `- ask_allowed=${String(state.ask_allowed ?? false)}`,
        `- plan_locked=${String(state.plan_locked ?? false)}`,
        `- replay_locked=${String(state.replay_locked ?? false)}`,
        `- replay_card_path=${state.replay_card_path ?? "null"}`,
        `- regression_profile_path=${state.regression_profile_path ?? "null"}`,
        `- allowed_phase_transitions=${nextPhases.join(", ") || "(none)"}`,
        "",
        "- feature_arch_scan 阶段由主 agent 原生委派给 python-feature-plan；这是 feature 阶段唯一允许全仓扫描的阶段。",
        "- feature_plan_draft 阶段由主 agent 原生委派给 python-feature-plan；禁止 repo-wide rescan，连续性依赖当前 card 目录产物，而不是 session id。",
        "- replay_build 阶段由主 agent 原生委派给 python-replay-build，并在推进 replay_locked 前审查 replay 真实来源与 regression profile。",
        "- plan_locked=false 时，禁止推进 replay_build / execute / test。",
        "- replay_locked=false 时，禁止推进 execute。",
        "- ask_allowed=false 时，不要走 python-ask。",
        "- test 阶段不得把 replay 结果当最终结论，正式测试必须使用非 replay 真实数据。",
        "- compact 后恢复时，先读 .opencode/runtime/current-phase.json，再读当前 card 目录最新产物。",
      ].join("\n"));
    },
  };
}
