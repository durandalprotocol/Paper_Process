import { promises as fs } from "node:fs";
import path from "node:path";

const RUNTIME_PATH = [".opencode", "runtime", "current-phase.json"];

type RuntimeState = {
  workflow?: string | null;
  phase?: string | null;
  card_dir?: string | null;
  card_path?: string | null;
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

async function readJson<T>(file: string): Promise<T | null> {
  try {
    const raw = await fs.readFile(file, "utf-8");
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

async function listLatestArtifacts(directory: string | null | undefined) {
  if (!directory) return [] as string[];
  try {
    const entries = await fs.readdir(directory, { withFileTypes: true });
    const names: string[] = [];
    for (const entry of entries) {
      if (entry.isFile() && entry.name.endsWith(".md")) names.push(entry.name);
      if (entry.isDirectory() && entry.name === "artifacts") {
        const artifacts = await fs.readdir(path.join(directory, "artifacts"), { withFileTypes: true });
        for (const artifact of artifacts) {
          if (artifact.isFile()) names.push(`artifacts/${artifact.name}`);
        }
      }
    }
    return names.sort();
  } catch {
    return [] as string[];
  }
}

export default async function compactionPlugin() {
  return {
    async "experimental.session.compacting"(_: { sessionID: string }, output: { context: string[]; prompt?: string }) {
      const runtimeFile = path.join(process.cwd(), ...RUNTIME_PATH);
      const runtime = await readJson<RuntimeState>(runtimeFile);
      if (!runtime || !runtime.phase || runtime.phase === "idle") return;

      const cardDir = runtime.card_dir ? path.join(process.cwd(), runtime.card_dir) : null;
      const latestArtifacts = await listLatestArtifacts(cardDir);

      const pointer = {
        workflow: runtime.workflow ?? null,
        phase: runtime.phase ?? null,
        card_dir: runtime.card_dir ?? null,
        card_path: runtime.card_path ?? null,
        selected_option: runtime.selected_option ?? null,
        plan_locked: runtime.plan_locked ?? false,
        replay_locked: runtime.replay_locked ?? false,
        ask_allowed: runtime.ask_allowed ?? false,
        allowed_next_agents: runtime.allowed_next_agents ?? [],
        require_mcp_review: runtime.require_mcp_review ?? false,
        replay_card_path: runtime.replay_card_path ?? null,
        regression_profile_path: runtime.regression_profile_path ?? null,
        real_data_sources_confirmed: runtime.real_data_sources_confirmed ?? false,
        latest_artifacts: latestArtifacts,
        resume_rule: [
          "Read .opencode/runtime/current-phase.json first",
          "Read the latest files from the current card directory before taking next action",
          "Do not rely on long chat history as the source of truth",
        ],
      };

      output.context.push(`PROJECT_PHASE_POINTER\n${JSON.stringify(pointer, null, 2)}`);
    },
  };
}
