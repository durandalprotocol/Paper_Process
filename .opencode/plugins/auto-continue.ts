import { appendFile } from "node:fs/promises";
import path from "node:path";

const CONTINUE_TEXT = "继续";
const ERROR_RETRY_DELAY_MS = 30_000;
const IDLE_RECHECK_DELAY_MS = 2_000;
const BUSY_RECHECK_DELAY_MS = 5_000;
const DEBUG_LOG = path.join(process.cwd(), "tmp", "auto-continue-debug.log");

type SessionInfo = {
  id: string;
  parentID?: string;
};

type SessionStatus =
  | { type: "idle" }
  | { type: "busy" }
  | { type: "retry"; attempt: number; message: string; next: number };

type ContinueReason = "idle" | "error";

type ScheduledTask = {
  timer: ReturnType<typeof setTimeout>;
  runAt: number;
  reason: ContinueReason;
};

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function debug(message: string, extra?: Record<string, unknown>) {
  const line = `[${new Date().toISOString()}] ${message}${extra ? ` ${JSON.stringify(extra)}` : ""}\n`;
  try {
    await appendFile(DEBUG_LOG, line, "utf-8");
  } catch {}
}

export default async function autoContinuePlugin({
  client,
  serverUrl,
  directory,
}: {
  client: any;
  serverUrl: URL;
  directory: string;
}) {
  const rootCache = new Map<string, string>();
  const childSessions = new Set<string>();
  const scheduled = new Map<string, ScheduledTask>();
  const suppressIdleUntil = new Map<string, number>();
  const inFlight = new Set<string>();

  async function getSession(sessionID: string): Promise<SessionInfo | undefined> {
    await debug("getSession.start", { sessionID });
    const result = await client.session
      .get({ sessionID })
      .then((res: any) => res.data)
      .catch(() => undefined);
    await debug("getSession.done", { sessionID, found: !!result?.id, parentID: result?.parentID });
    if (!result?.id) return undefined;
    return result as SessionInfo;
  }

  async function resolveRootSession(sessionID: string): Promise<string | undefined> {
    await debug("resolveRootSession.start", { sessionID });
    const cached = rootCache.get(sessionID);
    if (cached) {
      await debug("resolveRootSession.cache", { sessionID, rootSessionID: cached });
      return cached;
    }

    let current = sessionID;
    const visited: string[] = [];

    while (true) {
      visited.push(current);
      const session = await getSession(current);
      if (!session?.id) return undefined;
      if (!session.parentID) {
        for (const id of visited) rootCache.set(id, session.id);
        await debug("resolveRootSession.root", { sessionID, rootSessionID: session.id, visited });
        return session.id;
      }
      current = session.parentID;
    }
  }

  async function getRootStatus(sessionID: string): Promise<SessionStatus | undefined> {
    await debug("getRootStatus.start", { sessionID });
    const statuses = await client.session
      .status({})
      .then((res: any) => res.data ?? {})
      .catch(() => ({}));
    const status = statuses?.[sessionID] as SessionStatus | undefined;
    await debug("getRootStatus.done", { sessionID, status: status?.type ?? null });
    return status;
  }

  async function postContinue(rootSessionID: string, reason: ContinueReason) {
    await debug("postContinue.start", { rootSessionID, reason });
    if (inFlight.has(rootSessionID)) return;
    inFlight.add(rootSessionID);
    try {
      while (true) {
        const status = (await getRootStatus(rootSessionID)) ?? { type: "idle" };
        if (status.type === "busy" || status.type === "retry") {
          await debug("postContinue.wait", { rootSessionID, reason, status: status.type });
          await sleep(BUSY_RECHECK_DELAY_MS);
          continue;
        }

        await debug("postContinue.send", { rootSessionID, reason });
        const result = await client.session.prompt({
          path: { id: rootSessionID },
          body: {
            parts: [
              {
                type: "text",
                text: CONTINUE_TEXT,
                metadata: {
                  auto_continue_plugin: true,
                  reason,
                  triggeredAt: Date.now(),
                },
              },
            ],
          },
        });
        await debug("postContinue.response", {
          rootSessionID,
          reason,
          ok: !!result?.data?.info?.id,
          messageID: result?.data?.info?.id,
        });
        await debug("postContinue.sent", { rootSessionID, reason });
        return;
      }
    } catch (error) {
      await debug("postContinue.error", {
        rootSessionID,
        reason,
        error: error instanceof Error ? error.message : String(error),
      });
      console.error("[auto-continue] failed to prompt continue", {
        rootSessionID,
        reason,
        error,
      });
    } finally {
      inFlight.delete(rootSessionID);
    }
  }

  function schedule(rootSessionID: string, reason: ContinueReason, delayMs: number) {
    void debug("schedule.start", { rootSessionID, reason, delayMs });
    const runAt = Date.now() + delayMs;
    const existing = scheduled.get(rootSessionID);

    if (existing) {
      const existingWins =
        existing.runAt < runAt || (existing.runAt === runAt && existing.reason === "error" && reason === "idle");
      if (existingWins) {
        void debug("schedule.skip_existing", { rootSessionID, reason, delayMs, existingReason: existing.reason });
        return;
      }
      clearTimeout(existing.timer);
    }

    if (reason === "error") {
      suppressIdleUntil.set(rootSessionID, runAt);
    }

    const timer = setTimeout(async () => {
      await debug("schedule.fire", { rootSessionID, reason });
      scheduled.delete(rootSessionID);
      if (reason === "error") suppressIdleUntil.delete(rootSessionID);
      await postContinue(rootSessionID, reason);
    }, delayMs);

    scheduled.set(rootSessionID, { timer, runAt, reason });
  }

  async function onIdle(sessionID?: string) {
    await debug("onIdle.start", { sessionID });
    if (!sessionID) return;
    if (childSessions.has(sessionID)) {
      await debug("onIdle.skip_child_session", { sessionID });
      return;
    }
    const rootSessionID = (await resolveRootSession(sessionID)) ?? sessionID;
    if (rootSessionID !== sessionID) {
      childSessions.add(sessionID);
      await debug("onIdle.skip_resolved_child_session", { sessionID, rootSessionID });
      return;
    }
    if (rootSessionID === sessionID) {
      rootCache.set(sessionID, sessionID);
      await debug("onIdle.fallback_current_session", { sessionID, rootSessionID });
    }

    const suppressUntil = suppressIdleUntil.get(rootSessionID) ?? 0;
    if (suppressUntil > Date.now()) {
      await debug("onIdle.suppressed", { sessionID, rootSessionID, suppressUntil });
      return;
    }

    const current = await getRootStatus(rootSessionID);
    if (current?.type === "busy" || current?.type === "retry") {
      await debug("onIdle.defer", { sessionID, rootSessionID, status: current.type });
      schedule(rootSessionID, "idle", IDLE_RECHECK_DELAY_MS);
      return;
    }

    await debug("onIdle.schedule_now", { sessionID, rootSessionID });
    schedule(rootSessionID, "idle", 0);
  }

  async function onError(sessionID?: string) {
    await debug("onError.start", { sessionID });
    if (!sessionID) return;
    if (childSessions.has(sessionID)) {
      await debug("onError.skip_child_session", { sessionID });
      return;
    }
    const rootSessionID = (await resolveRootSession(sessionID)) ?? sessionID;
    if (rootSessionID !== sessionID) {
      childSessions.add(sessionID);
      await debug("onError.skip_resolved_child_session", { sessionID, rootSessionID });
      return;
    }
    if (rootSessionID === sessionID) {
      rootCache.set(sessionID, sessionID);
      await debug("onError.fallback_current_session", { sessionID, rootSessionID });
    }
    await debug("onError.schedule", { sessionID, rootSessionID });
    schedule(rootSessionID, "error", ERROR_RETRY_DELAY_MS);
  }

  return {
    async event({ event }: { event: { type: string; properties?: Record<string, any> } }) {
      await debug("event", { type: event.type, sessionID: event.properties?.sessionID });
      switch (event.type) {
        case "session.idle":
          await onIdle(event.properties?.sessionID);
          return;
        case "session.error":
          await onError(event.properties?.sessionID);
          return;
        case "session.created": {
          const info = event.properties?.info;
          await debug("session.created", {
            sessionID: event.properties?.sessionID,
            infoID: info?.id,
            parentID: info?.parentID,
          });
          if (info?.id && !info.parentID) rootCache.set(info.id, info.id);
          if (info?.id && info?.parentID) {
            childSessions.add(info.id);
            const root = rootCache.get(info.parentID);
            if (root) rootCache.set(info.id, root);
          }
          return;
        }
        default:
          return;
      }
    },
  };
}
