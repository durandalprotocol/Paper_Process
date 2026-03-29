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

type PrdAuditResult = {
  card_path?: string | null;
  review_scope?: string | null;
  reviewed_artifacts?: unknown[];
  reviewed_prd_items?: unknown[];
  reviewed_architecture_items?: unknown[];
  artifact_judgements?: unknown[];
  alignment_status?: string | null;
  architecture_alignment_status?: string | null;
  optimality_status?: string | null;
  result_alignment_status?: string | null;
  blocking_issues?: unknown[];
  non_blocking_issues?: unknown[];
  missing_evidence?: unknown[];
  recommended_next_action?: string | null;
  can_advance_phase?: boolean;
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
  allowed_next_agents: [
    "python",
    "python-init",
    "python-debug-plan",
    "python-feature-plan",
    "python-context-tools",
    "python-card-tools",
    "python-regression-tools",
    "python-ui-check-tools",
    "python-git-tools",
    "python-prd-audit",
  ],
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

const DEBUG_PHASES = new Set(["debug_plan", "executing", "testing", "mcp_review", "done"]);

const FEATURE_PHASE_ORDER = [
  "idle",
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
] as const;

const DEBUG_PHASE_ORDER = [
  "idle",
  "debug_plan",
  "executing",
  "testing",
  "mcp_review",
  "done",
] as const;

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

function isPhaseAllowedForWorkflow(
  workflow: string | null | undefined,
  phase: string | null | undefined,
) {
  if (!phase || phase === "idle") return true;
  if (workflow === FEATURE_WORKFLOW) return FEATURE_PHASES.has(phase);
  if (workflow === DEBUG_WORKFLOW) return DEBUG_PHASES.has(phase);
  if (workflow === IDLE_WORKFLOW || workflow == null) return phase === "idle";
  return false;
}

function allowedPhaseTransitions(
  workflow: string | null | undefined,
  phase: string | null | undefined,
) {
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

function getPhaseOrder(workflow: string | null | undefined) {
  if (workflow === FEATURE_WORKFLOW) return FEATURE_PHASE_ORDER;
  if (workflow === DEBUG_WORKFLOW) return DEBUG_PHASE_ORDER;
  return ["idle"] as const;
}

function getPhaseIndex(
  workflow: string | null | undefined,
  phase: string | null | undefined,
) {
  const order = getPhaseOrder(workflow);
  const normalized = phase ?? "idle";
  return order.indexOf(normalized as never);
}

function isRollback(
  workflow: string | null | undefined,
  currentPhase: string | null | undefined,
  nextPhase: string | null | undefined,
) {
  const currentIndex = getPhaseIndex(workflow, currentPhase);
  const nextIndex = getPhaseIndex(workflow, nextPhase);
  if (currentIndex === -1 || nextIndex === -1) return false;
  return nextIndex < currentIndex;
}

function normalizePhaseForWorkflow(
  workflow: string | null | undefined,
  phase: string | null | undefined,
): string | null {
  if (!workflow || workflow === IDLE_WORKFLOW) return "idle";
  if (!phase) return "idle";
  if (isPhaseAllowedForWorkflow(workflow, phase)) return phase;
  return "idle";
}

function normalizeRollbackState(state: RuntimeState): RuntimeState {
  const workflow = state.workflow ?? inferWorkflowFromPhase(state.phase) ?? IDLE_WORKFLOW;
  const phase = normalizePhaseForWorkflow(workflow, state.phase);

  const next: RuntimeState = {
    ...DEFAULT_STATE,
    ...state,
    workflow,
    phase,
  };

  if (workflow === FEATURE_WORKFLOW) {
    const idx = getPhaseIndex(workflow, phase);

    if (idx < getPhaseIndex(workflow, "feature_arch_review")) {
      next.architecture_selected = false;
      next.selected_option = null;
    }

    if (idx < getPhaseIndex(workflow, "plan_locked")) {
      next.plan_locked = false;
    }

    if (idx < getPhaseIndex(workflow, "replay_locked")) {
      next.replay_locked = false;
      next.replay_card_path = null;
      next.regression_profile_path = null;
      next.real_data_sources_confirmed = false;
    }

    if (idx < getPhaseIndex(workflow, "mcp_review")) {
      next.require_mcp_review = false;
    }

    if (phase === "idle") {
      next.plan_locked = false;
      next.replay_locked = false;
      next.require_mcp_review = false;
      next.replay_card_path = null;
      next.regression_profile_path = null;
      next.real_data_sources_confirmed = false;
      next.architecture_selected = false;
      next.selected_option = null;
    }

    return next;
  }

  if (workflow === DEBUG_WORKFLOW) {
    const idx = getPhaseIndex(workflow, phase);

    next.architecture_selected = false;
    next.selected_option = null;
    next.replay_locked = false;
    next.replay_card_path = null;
    next.regression_profile_path = null;
    next.real_data_sources_confirmed = false;

    if (idx < getPhaseIndex(workflow, "mcp_review")) {
      next.require_mcp_review = false;
    }

    return next;
  }

  return { ...DEFAULT_STATE, ...state, workflow: IDLE_WORKFLOW, phase: "idle" };
}

function isCrossWorkflowRollback(
  currentWorkflow: string | null | undefined,
  currentPhase: string | null | undefined,
  targetWorkflow: string | null | undefined,
  nextPhase: string | null | undefined,
) {
  if (targetWorkflow == null) return false;
  if (currentWorkflow == null) return false;

  if (currentWorkflow === targetWorkflow) {
    return isRollback(targetWorkflow, currentPhase, nextPhase);
  }

  if (nextPhase == null || nextPhase === "idle") return true;
  return true;
}

function requireCardPointers(state: RuntimeState, phase: string) {
  if (!state.card_dir || !state.card_path) {
    throw new Error(`${phase} 阶段要求 current-phase.json 中必须存在 card_dir 与 card_path`);
  }
}

function normalizeRepoRelative(value: string | null | undefined) {
  return value ? value.replace(/\\/g, "/") : null;
}

async function assertPathExists(targetPath: string, message: string) {
  try {
    await fs.access(targetPath);
  } catch {
    throw new Error(message);
  }
}

function cardDirectoryPath(directory: string, state: RuntimeState) {
  requireCardPointers(state, state.phase ?? "unknown");
  return path.join(directory, state.card_dir!);
}

async function ensureCardContext(directory: string, state: RuntimeState, stage: string) {
  requireCardPointers(state, stage);
  await assertPathExists(
    cardDirectoryPath(directory, state),
    `${stage} 前 card_dir 指向的目录不存在: ${state.card_dir}`,
  );
  await assertPathExists(
    path.join(directory, state.card_path!),
    `${stage} 前 card_path 指向的文件不存在: ${state.card_path}`,
  );
}

function ensureNonEmptyArray(value: unknown, message: string) {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(message);
  }
}

function ensurePresentString(value: unknown, message: string) {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(message);
  }
}

async function readAuditResult(
  directory: string,
  state: RuntimeState,
  stage: string,
): Promise<PrdAuditResult> {
  requireCardPointers(state, stage);
  const auditPath = path.join(cardDirectoryPath(directory, state), "artifacts", "prd-audit-result.json");
  let raw: string;
  try {
    raw = await fs.readFile(auditPath, "utf-8");
  } catch {
    throw new Error(
      `${stage} 前必须存在 artifacts/prd-audit-result.json；phase-guard 只把 audit 作为硬性产物门槛。`,
    );
  }

  try {
    return JSON.parse(raw) as PrdAuditResult;
  } catch (error) {
    throw new Error(
      `${stage} 前 artifacts/prd-audit-result.json 必须是合法 JSON: ${
        error instanceof Error ? error.message : String(error)
      }`,
    );
  }
}

async function ensureAuditGate(
  directory: string,
  state: RuntimeState,
  stage: string,
  expectedScopes: string[],
) {
  await ensureCardContext(directory, state, stage);
  const audit = await readAuditResult(directory, state, stage);

  ensurePresentString(
    audit.review_scope,
    `${stage} 前 audit 必须显式写出 review_scope，并标明本轮是 scan / draft / execute / test 中的哪一类审查。`,
  );
  if (!expectedScopes.includes(audit.review_scope!)) {
    throw new Error(
      `${stage} 前 audit.review_scope=${audit.review_scope} 不满足要求；当前阶段要求 scope ∈ ${expectedScopes.join(
        ", ",
      )}。`,
    );
  }

  if (audit.can_advance_phase !== true) {
    throw new Error(`${stage} 前 audit.can_advance_phase 必须为 true，否则 phase-guard 不允许推进。`);
  }

  ensureNonEmptyArray(
    audit.reviewed_prd_items,
    `${stage} 前 audit 必须显式写出 reviewed_prd_items，不能只给过程结论。`,
  );
  ensureNonEmptyArray(
    audit.reviewed_architecture_items,
    `${stage} 前 audit 必须显式写出 reviewed_architecture_items，不能跳过 architecture 对齐审查。`,
  );
  ensureNonEmptyArray(
    audit.reviewed_artifacts,
    `${stage} 前 audit 必须显式写出 reviewed_artifacts，并说明实际读过哪些产物。`,
  );
  ensureNonEmptyArray(
    audit.artifact_judgements,
    `${stage} 前 audit 必须显式写出 artifact_judgements，说明哪些是原始产物、为什么它们会影响后续流程、以及它们的具体缺陷。`,
  );

  ensurePresentString(audit.alignment_status, `${stage} 前 audit 必须显式写出 alignment_status。`);
  ensurePresentString(
    audit.architecture_alignment_status,
    `${stage} 前 audit 必须显式写出 architecture_alignment_status。`,
  );
  ensurePresentString(audit.optimality_status, `${stage} 前 audit 必须显式写出 optimality_status。`);
  ensurePresentString(
    audit.result_alignment_status,
    `${stage} 前 audit 必须显式写出 result_alignment_status。`,
  );

  if (Array.isArray(audit.blocking_issues) && audit.blocking_issues.length > 0) {
    throw new Error(`${stage} 前 audit.blocking_issues 不能为空；存在阻断项时不允许推进 phase。`);
  }

  if (
    normalizeRepoRelative(audit.card_path) &&
    normalizeRepoRelative(state.card_path) &&
    normalizeRepoRelative(audit.card_path) !== normalizeRepoRelative(state.card_path)
  ) {
    throw new Error(
      `${stage} 前 audit.card_path=${audit.card_path} 与当前 state.card_path=${state.card_path} 不一致；必须先对当前 card 重新审查。`,
    );
  }

  return audit;
}

async function validatePhaseUpdate(
  current: RuntimeState,
  nextInput: RuntimeState,
  args: Record<string, unknown>,
  directory: string,
) {
  const requestedWorkflow = args.workflow;
  const requestedPhase = args.phase;

  const targetWorkflow =
    nextInput.workflow ?? inferWorkflowFromPhase(nextInput.phase) ?? current.workflow ?? IDLE_WORKFLOW;

  if (!isPhaseAllowedForWorkflow(targetWorkflow, nextInput.phase)) {
    throw new Error(`phase=${nextInput.phase} 与 workflow=${targetWorkflow} 不匹配`);
  }

  if (
    typeof requestedWorkflow === "string" &&
    !isPhaseAllowedForWorkflow(requestedWorkflow, nextInput.phase)
  ) {
    throw new Error(`workflow=${requestedWorkflow} 不允许 phase=${nextInput.phase}`);
  }

  const currentWorkflow = current.workflow ?? inferWorkflowFromPhase(current.phase) ?? IDLE_WORKFLOW;
  const currentPhase = current.phase ?? "idle";
  const nextPhase = nextInput.phase ?? "idle";

  let next = { ...nextInput, workflow: targetWorkflow, phase: nextPhase };

  const workflowChanged = requestedWorkflow !== undefined && targetWorkflow !== currentWorkflow;
  const phaseChanged = requestedPhase !== undefined && nextPhase !== currentPhase;

  const rollbackLike =
    workflowChanged ||
    (phaseChanged &&
      currentWorkflow === targetWorkflow &&
      isRollback(targetWorkflow, currentPhase, nextPhase)) ||
    isCrossWorkflowRollback(currentWorkflow, currentPhase, targetWorkflow, nextPhase);

  if (rollbackLike) {
    next = normalizeRollbackState(next);
    return next;
  }

  if (phaseChanged) {
    const transitionWorkflow =
      current.workflow && current.workflow !== IDLE_WORKFLOW ? current.workflow : targetWorkflow;
    const allowed = allowedPhaseTransitions(transitionWorkflow, current.phase);
    if (!allowed.includes(nextPhase)) {
      throw new Error(
        `非法 phase 跳转：workflow=${transitionWorkflow}, ${current.phase ?? "idle"} -> ${nextPhase}; 允许值=${
          allowed.join(", ") || "(none)"
        }`,
      );
    }
  }

  if (nextPhase === "feature_arch_scan") {
    requireCardPointers(next, nextPhase);
  }

  if (nextPhase === "feature_arch_review") {
    requireCardPointers(next, nextPhase);
    await ensureAuditGate(directory, next, nextPhase, ["scan"]);
  }

  if (nextPhase === "feature_plan_draft") {
    requireCardPointers(next, nextPhase);
    if (!next.architecture_selected || !next.selected_option) {
      throw new Error(`${nextPhase} 前必须已确认 architecture_selected=true 且 selected_option 非空`);
    }
  }

  if (nextPhase === "plan_locked") {
    if (next.plan_locked !== true) {
      throw new Error("进入 plan_locked 前必须先满足 PLAN_LOCKED=true");
    }
    await ensureCardContext(directory, next, nextPhase);
    await ensureAuditGate(directory, next, nextPhase, ["draft"]);
  }

  if (nextPhase === "replay_build") {
    if (next.plan_locked !== true) {
      throw new Error("进入 replay_build 前必须先满足 PLAN_LOCKED=true");
    }
    await ensureCardContext(directory, next, nextPhase);
  }

  if (nextPhase === "replay_locked") {
    if (next.replay_locked !== true) {
      throw new Error("进入 replay_locked 前必须先满足 replay_locked=true");
    }
    if (next.real_data_sources_confirmed !== true) {
      throw new Error("进入 replay_locked 前必须确认真实数据来源已登记");
    }
    if (next.plan_locked !== true) {
      throw new Error("进入 replay_locked 前必须仍保持 PLAN_LOCKED=true");
    }
    if (!next.replay_card_path || !next.regression_profile_path) {
      throw new Error("进入 replay_locked 前必须写入 replay_card_path 与 regression_profile_path");
    }
    await ensureCardContext(directory, next, nextPhase);
  }

  if (nextPhase === "executing") {
    if (next.plan_locked !== true) {
      throw new Error("进入 executing 前必须仍保持 PLAN_LOCKED=true");
    }
    if (targetWorkflow === FEATURE_WORKFLOW && next.replay_locked !== true) {
      throw new Error("feature workflow 进入 executing 前必须先满足 replay_locked=true");
    }
    if (targetWorkflow === DEBUG_WORKFLOW && currentPhase === "debug_plan") {
      await ensureAuditGate(directory, next, nextPhase, ["draft"]);
    } else {
      await ensureCardContext(directory, next, nextPhase);
    }
  }

  if (nextPhase === "testing") {
    if (next.plan_locked !== true) {
      throw new Error("进入 testing 前必须仍保持 PLAN_LOCKED=true");
    }
    await ensureAuditGate(directory, next, nextPhase, ["execute"]);
  }

  if (currentPhase === "testing" && (nextPhase === "mcp_review" || nextPhase === "done")) {
    await ensureAuditGate(directory, next, nextPhase, ["test"]);
  }

  return next;
}

export default async function phaseGuardPlugin() {
  return {
    tool: {
      phase_update: tool({
        description:
          "更新 .opencode/runtime/current-phase.json。仅写入 phase 控制面，不写业务正文；支持同 workflow 与跨 workflow 任意回退。回退时自动清理不再成立的锁、路径和确认位。",
        args: {
          workflow: tool.schema
            .string()
            .nullable()
            .optional()
            .describe("当前 workflow，例如 feature_change / debug_fix / idle"),
          phase: tool.schema
            .string()
            .nullable()
            .optional()
            .describe("当前 phase，例如 feature_arch_scan / feature_plan_draft / plan_locked"),
          card_dir: tool.schema.string().nullable().optional().describe("当前 card 目录相对路径"),
          card_path: tool.schema.string().nullable().optional().describe("当前正式 card 路径"),
          architecture_selected: tool.schema.boolean().optional().describe("是否已选定架构"),
          selected_option: tool.schema
            .string()
            .nullable()
            .optional()
            .describe("当前选中的方案，例如 option_a"),
          ask_allowed: tool.schema.boolean().optional().describe("当前是否允许 ask"),
          allowed_next_agents: tool.schema
            .array(tool.schema.string())
            .optional()
            .describe("当前允许的下一步 agent 列表"),
          plan_locked: tool.schema.boolean().optional().describe("当前是否已 PLAN_LOCKED=true"),
          replay_locked: tool.schema.boolean().optional().describe("当前是否已 replay_locked=true"),
          require_mcp_review: tool.schema.boolean().optional().describe("当前是否需要 mcp_review"),
          replay_card_path: tool.schema
            .string()
            .nullable()
            .optional()
            .describe("当前 replay-sources 路径"),
          regression_profile_path: tool.schema
            .string()
            .nullable()
            .optional()
            .describe("当前 regression-profile 路径"),
          real_data_sources_confirmed: tool.schema
            .boolean()
            .optional()
            .describe("当前是否已确认真实数据来源"),
        },
        async execute(args, context) {
          const current = await readState(context.directory);
          const nextInput: RuntimeState = {
            ...current,
            ...Object.fromEntries(Object.entries(args).filter(([, value]) => value !== undefined)),
          };
          const next = await validatePhaseUpdate(
            current,
            nextInput,
            args as Record<string, unknown>,
            context.directory,
          );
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
      const nextPhases = allowedPhaseTransitions(state.workflow ?? IDLE_WORKFLOW, state.phase);
      output.system.push(
        [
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
          "- 支持同 workflow 与跨 workflow 任意回退；回退时自动清理不再成立的锁、路径和确认位。",
          "- 前进仍按严格 phase transition 与状态位校验执行。",
          "- feature_arch_scan 阶段由主 agent 原生委派给 python-feature-plan；这是 feature 阶段唯一允许全仓扫描的阶段。",
          "- feature_plan_draft 阶段由主 agent 原生委派给 python-feature-plan；禁止 repo-wide rescan，连续性依赖当前 card 目录产物，而不是 session id。",
          "- replay_build 阶段由主 agent 原生委派给 python-replay-build，并在推进 replay_locked 前审查 replay 真实来源与 regression profile。",
          "- plan_locked=false 时，禁止推进 replay_build / execute / test。",
          "- replay_locked=false 时，禁止推进 execute。",
          "- phase-guard.ts 只把 artifacts/prd-audit-result.json 当作唯一硬性产物门槛；其他 card 产物由主 agent、业务子 agent 与审查流程自行负责。",
          "- feature_arch_scan -> feature_arch_review 前必须先有 scope=scan 且 can_advance_phase=true 的 audit。",
          "- feature_plan_draft -> plan_locked，以及 debug_plan -> executing 前必须先有 scope=draft 且 can_advance_phase=true 的 audit。",
          "- executing -> testing 前必须先有 scope=execute 且 can_advance_phase=true 的 audit。",
          "- testing -> mcp_review / done 前必须先有 scope=test 且 can_advance_phase=true 的 audit。",
          "- audit 必须默认高怀疑，并显式写出 reviewed_artifacts、reviewed_prd_items、reviewed_architecture_items 与 artifact_judgements；否则视为证据不足。",
          "- python-prd-audit 是公开可见的硬监督子 agent；主 agent 与业务子 agent 都可以显式调用它，但推进 phase 的决定仍由 caller 完成。",
          "- execute 阶段必须围绕 PRD 推进当前阶段最优实现，并遵守“每组强相关改动 -> 最小相关回归 -> 全仓 commit”的节奏；小步的是验证与提交粒度，不是实现质量标准。",
          "- ask_allowed=false 时，不要走 python-ask。",
          "- test 阶段不得把 replay 结果当最终结论，正式测试必须使用非 replay 真实数据，并默认先自行审查是否对齐 PRD、是否达到当前阶段最优实现。",
          "- compact 后恢复时，先读 .opencode/runtime/current-phase.json，再读当前 card 目录最新产物。",
        ].join("\n"),
      );
    },
  };
}
