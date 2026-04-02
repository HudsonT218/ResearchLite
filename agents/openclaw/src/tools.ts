import { Type } from "@sinclair/typebox";
import { execFileSync } from "child_process";

/**
 * Run a researchlite CLI command via Python subprocess.
 * Returns stdout, stderr, and exit code. Never throws.
 */
function runResearchLite(args: string[]): {
  stdout: string;
  stderr: string;
  exitCode: number;
} {
  try {
    const stdout = execFileSync("python", ["-m", "researchlite", ...args], {
      encoding: "utf-8",
      timeout: 120_000,
    });
    return { stdout, stderr: "", exitCode: 0 };
  } catch (err: any) {
    return {
      stdout: err.stdout || "",
      stderr: err.stderr || err.message,
      exitCode: err.status || 1,
    };
  }
}

/** Format a result as tool content blocks. */
function textContent(text: string) {
  return { content: [{ type: "text" as const, text }] };
}

/** Try to parse JSON and return pretty-printed, or return raw text. */
function jsonOrTextContent(raw: string) {
  try {
    const parsed = JSON.parse(raw);
    return textContent(JSON.stringify(parsed, null, 2));
  } catch {
    return textContent(raw);
  }
}

// ---------------------------------------------------------------------------
// Tool: researchlite_init
// ---------------------------------------------------------------------------

export const initTool = {
  name: "researchlite_init",
  description:
    "Initialize a new ResearchLite research/improvement loop. " +
    "Creates goal.md, progress.md, results.json, config.yaml, and " +
    "evaluation/scorer.py in the working directory.",
  parameters: Type.Object({
    working_dir: Type.String({
      description:
        "Path to the loop working directory. Will be created if it doesn't exist.",
    }),
    goal: Type.String({
      description:
        "The objective for the loop. One clear sentence describing what to achieve.",
    }),
    time_budget: Type.Optional(
      Type.String({
        description: "Time budget (e.g., '30m', '1h', '2h'). Default: 30m.",
        default: "30m",
      })
    ),
    compute_budget: Type.Optional(
      Type.Number({
        description: "Maximum number of iterations. Default: 50.",
        default: 50,
      })
    ),
    eval_script: Type.Optional(
      Type.String({
        description: "Path to a custom evaluation scorer script.",
      })
    ),
  }),
  async execute(
    _id: string,
    params: {
      working_dir: string;
      goal: string;
      time_budget?: string;
      compute_budget?: number;
      eval_script?: string;
    }
  ) {
    const args = [
      "init",
      "--working-dir",
      params.working_dir,
      "--goal",
      params.goal,
    ];
    if (params.time_budget) args.push("--time-budget", params.time_budget);
    if (params.compute_budget !== undefined)
      args.push("--compute-budget", String(params.compute_budget));
    if (params.eval_script) args.push("--eval-script", params.eval_script);

    const result = runResearchLite(args);

    if (result.exitCode !== 0) {
      return textContent(`Error initializing loop: ${result.stderr}`);
    }
    return textContent(result.stdout);
  },
};

// ---------------------------------------------------------------------------
// Tool: researchlite_run
// ---------------------------------------------------------------------------

export const runTool = {
  name: "researchlite_run",
  description:
    "Run one evaluation iteration of the ResearchLite loop. " +
    "Evaluates the current state, compares to previous best, and decides " +
    "keep or revert. Returns JSON with decision, metrics, score, and reasoning.",
  parameters: Type.Object({
    working_dir: Type.String({
      description: "Path to the loop working directory.",
    }),
    iteration: Type.Optional(
      Type.Number({
        description: "Override the iteration number (default: auto-increment).",
      })
    ),
    dry_run: Type.Optional(
      Type.Boolean({
        description:
          "If true, evaluate but don't update state files. Default: false.",
        default: false,
      })
    ),
  }),
  async execute(
    _id: string,
    params: { working_dir: string; iteration?: number; dry_run?: boolean }
  ) {
    const args = ["run", "--working-dir", params.working_dir];
    if (params.iteration !== undefined)
      args.push("--iteration", String(params.iteration));
    if (params.dry_run) args.push("--dry-run");

    const result = runResearchLite(args);

    if (result.exitCode !== 0) {
      return textContent(`Error running iteration: ${result.stderr}`);
    }
    return jsonOrTextContent(result.stdout);
  },
};

// ---------------------------------------------------------------------------
// Tool: researchlite_status
// ---------------------------------------------------------------------------

export const statusTool = {
  name: "researchlite_status",
  description:
    "Show the current status of a ResearchLite loop: iteration count, " +
    "best score, budget usage, and recommendation.",
  parameters: Type.Object({
    working_dir: Type.String({
      description: "Path to the loop working directory.",
    }),
  }),
  async execute(_id: string, params: { working_dir: string }) {
    const result = runResearchLite([
      "status",
      "--working-dir",
      params.working_dir,
      "--format",
      "json",
    ]);

    if (result.exitCode !== 0) {
      return textContent(`Error getting status: ${result.stderr}`);
    }
    return jsonOrTextContent(result.stdout);
  },
};

// ---------------------------------------------------------------------------
// Tool: researchlite_revert
// ---------------------------------------------------------------------------

export const revertTool = {
  name: "researchlite_revert",
  description:
    "Revert the ResearchLite loop to the last 'keep' state. " +
    "Use when you want to manually roll back after a bad iteration.",
  parameters: Type.Object({
    working_dir: Type.String({
      description: "Path to the loop working directory.",
    }),
  }),
  async execute(_id: string, params: { working_dir: string }) {
    const result = runResearchLite([
      "revert",
      "--working-dir",
      params.working_dir,
    ]);

    if (result.exitCode !== 0) {
      return textContent(`Error reverting: ${result.stderr}`);
    }
    return textContent(result.stdout);
  },
};

// ---------------------------------------------------------------------------
// Tool: researchlite_report
// ---------------------------------------------------------------------------

export const reportTool = {
  name: "researchlite_report",
  description:
    "Generate a summary report of the ResearchLite loop — " +
    "all iterations, scores, decisions, and key learnings.",
  parameters: Type.Object({
    working_dir: Type.String({
      description: "Path to the loop working directory.",
    }),
    format: Type.Optional(
      Type.Union(
        [Type.Literal("text"), Type.Literal("json"), Type.Literal("markdown")],
        {
          description: "Report output format. Default: markdown.",
          default: "markdown",
        }
      )
    ),
  }),
  async execute(
    _id: string,
    params: { working_dir: string; format?: "text" | "json" | "markdown" }
  ) {
    const fmt = params.format || "markdown";
    const result = runResearchLite([
      "report",
      "--working-dir",
      params.working_dir,
      "--format",
      fmt,
    ]);

    if (result.exitCode !== 0) {
      return textContent(`Error generating report: ${result.stderr}`);
    }

    if (fmt === "json") {
      return jsonOrTextContent(result.stdout);
    }
    return textContent(result.stdout);
  },
};
