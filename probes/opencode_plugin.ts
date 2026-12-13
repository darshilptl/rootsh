// Probe plugin for OpenCode (docs/phases/13). ROOTSH_PROBE_MODE picks one
// behaviour; everything else is left to OpenCode.
import { Plugin } from "@opencode/plugin"
import { appendFileSync } from "node:fs"

const mode = process.env.ROOTSH_PROBE_MODE ?? "none"
const seen = (hook: string) => appendFileSync(process.env.ROOTSH_PROBE_LOG!, hook + "\n")
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

if (mode === "load_throw") throw new Error("rootsh probe: load failed")

export default Plugin.define({
  id: "rootsh-probe",
  async setup(ctx) {
    seen("setup")
    if (mode === "setup_throw") throw new Error("rootsh probe: setup failed")
    await ctx.tool.hook("execute.before", async () => {
      seen("execute.before")
      if (mode === "throw") throw new Error("rootsh probe: throw")
      if (mode === "reject_late") {
        await wait(20_000)
        throw new Error("rootsh probe: late throw")
      }
      if (mode === "exit") process.exit(1)
    })
    await ctx.permission.hook("evaluate", (event) => {
      seen("permission.evaluate")
      if (mode === "ask" || mode === "deny") {
        event.effect = mode
        event.message = `rootsh probe: ${mode}`
      }
    })
  },
})
