// Stands in for OpenCode's V2 plugin host, which the tests cannot start: it
// hands the plugin a context with the two APIs it uses and replays the steps.
import { readFileSync } from "node:fs"
import { pathToFileURL } from "node:url"

const [pluginPath, directory] = process.argv.slice(2)
const steps = JSON.parse(readFileSync(0, "utf8"))
const { default: plugin } = await import(pathToFileURL(pluginPath).href)
const toolHooks = {}
let deliverEvent = () => {}
const ctx = {
  location: { directory },
  tool: { hook: async (name, handler) => { toolHooks[name] = handler } },
  event: {
    async *subscribe({ signal }) {
      while (!signal.aborted) yield await new Promise((resolve) => { deliverEvent = resolve })
    },
  },
}
const stop = await plugin.setup(ctx)
for (const step of steps) {
  if (step.event) deliverEvent(step.event)
  else toolHooks["execute.after"](step.toolExecuted)
  await new Promise((resolve) => setImmediate(resolve))
}
stop()
