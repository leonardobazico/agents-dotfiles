import { spawn } from "node:child_process"
import { existsSync } from "node:fs"
import { homedir } from "node:os"
import { join } from "node:path"

const COUNTED_TOOLS = new Set(["skill", "read"])
const SESSION_EVENTS = ["session.created", "session.execution.started"]

function sendToUsageLog(payload) {
  try {
    const usageLog = join(process.env.HOME || homedir(), ".local/bin/usage-log")
    if (!existsSync(usageLog)) return
    // Detached so the logger survives `opencode run` exiting right after a call.
    const child = spawn(usageLog, ["opencode"], {
      detached: true,
      stdio: ["pipe", "ignore", "ignore"],
    })
    child.on("error", () => {})
    child.unref()
    child.stdin.on("error", () => {})
    child.stdin.end(JSON.stringify(payload))
  } catch {}
}

function createSessionTracker() {
  const parents = new Map()
  const started = new Set()
  const rootOf = (sessionID) => {
    let root = sessionID
    while (parents.has(root)) root = parents.get(root)
    return root
  }
  return {
    remember({ sessionID, parentID }) {
      if (sessionID && parentID) parents.set(sessionID, parentID)
    },
    firstStart(sessionID) {
      if (!sessionID || started.has(sessionID)) return false
      started.add(sessionID)
      return true
    },
    parentOf(sessionID) {
      const root = rootOf(sessionID)
      return root === sessionID ? undefined : root
    },
  }
}

function onSessionEvent(sessions, event) {
  const data = event?.data ?? {}
  if (event?.type === "session.created") return sessions.remember(data)
  // OpenCode sends no session.created for a session whose creation loads this
  // plugin, so the first execution of each session stands in for its start.
  if (event?.type !== "session.execution.started") return
  if (!sessions.firstStart(data.sessionID)) return
  sendToUsageLog({
    event: event.type,
    sessionID: data.sessionID,
    parentID: sessions.parentOf(data.sessionID),
  })
}

function onToolExecuted(sessions, directory, event) {
  if (event?.status !== "completed" || !COUNTED_TOOLS.has(event.tool)) return
  sendToUsageLog({
    event: "tool.execute.after",
    tool: event.tool,
    args: event.input,
    sessionID: event.sessionID,
    parentID: sessions.parentOf(event.sessionID),
    directory,
  })
}

async function followSessions(ctx, sessions, signal) {
  try {
    for await (const event of ctx.event.subscribe({ signal, types: SESSION_EVENTS })) {
      onSessionEvent(sessions, event)
    }
  } catch {}
}

export default {
  id: "agents-dotfiles-usage",
  async setup(ctx) {
    try {
      const sessions = createSessionTracker()
      const controller = new AbortController()
      await ctx.tool.hook("execute.after", (event) => {
        try {
          onToolExecuted(sessions, ctx.location?.directory, event)
        } catch {}
      })
      followSessions(ctx, sessions, controller.signal)
      return () => controller.abort()
    } catch {}
  },
}
