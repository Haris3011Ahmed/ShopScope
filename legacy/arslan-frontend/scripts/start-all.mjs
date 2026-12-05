import { spawn, execFileSync } from "node:child_process";
import { createInterface } from "node:readline";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const integrationDir = path.resolve(frontendDir, "..");
const backendDir = path.join(integrationDir, "haris-sales-operations-backend");
const agenticDir = path.join(integrationDir, "arslan-agentic-backend");
const windows = process.platform === "win32";
const tasks = [
  {
    name: "web",
    command: process.execPath,
    args: [path.join(frontendDir, "node_modules", "vite", "bin", "vite.js")],
    cwd: frontendDir,
  },
  {
    name: "api",
    command: path.join(backendDir, ".venv", "Scripts", "fastapi.exe"),
    args: ["dev", "app/main.py"],
    cwd: backendDir,
  },
  {
    name: "ai",
    command: path.join(agenticDir, ".venv", "Scripts", "python.exe"),
    args: ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
    cwd: agenticDir,
  },
];

const children = [];
let stopping = false;

function stopAll() {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (!child.pid) continue;
    if (windows) {
      try {
        execFileSync("taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" });
      } catch {
        // It may already have exited.
      }
    } else {
      child.kill("SIGTERM");
    }
  }
}

function pipeOutput(stream, task, destination) {
  const lines = createInterface({ input: stream });
  lines.on("line", (line) => destination.write(`[${task}] ${line}\n`));
}

for (const task of tasks) {
  const child = spawn(task.command, task.args, { cwd: task.cwd, stdio: ["ignore", "pipe", "pipe"] });
  children.push(child);
  pipeOutput(child.stdout, task.name, process.stdout);
  pipeOutput(child.stderr, task.name, process.stderr);
  child.on("error", (error) => {
    process.stderr.write(`[${task.name}] Failed to start: ${error.message}\n`);
    process.exitCode = 1;
    stopAll();
  });
  child.on("close", (code) => {
    if (!stopping) {
      process.stderr.write(`[${task.name}] Exited (${code ?? "no code"}); stopping the other services.\n`);
      process.exitCode = code || 1;
      stopAll();
    }
  });
}

process.stdout.write("ShopScope services started. Press Ctrl+C to stop all three.\n");
process.on("SIGINT", stopAll);
process.on("SIGTERM", stopAll);
