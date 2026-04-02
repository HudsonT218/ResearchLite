import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import {
  initTool,
  runTool,
  statusTool,
  revertTool,
  reportTool,
} from "./tools.js";

export default definePluginEntry({
  id: "researchlite",
  name: "ResearchLite",
  description:
    "A general-purpose research and improvement loop. " +
    "Provides structured iteration, externalized memory, objective evaluation, " +
    "and keep-or-revert logic for any task.",
  register(api) {
    api.registerTool(initTool);
    api.registerTool(runTool);
    api.registerTool(statusTool);
    api.registerTool(revertTool);
    api.registerTool(reportTool);
  },
});
