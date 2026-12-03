#!/usr/bin/env node
// Launches the bundled Echo Well MCP bridge with the system python.
const { spawn } = require("child_process");
const path = require("path");
const py = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const child = spawn(py, ["-X", "utf8", path.join(__dirname, "..", "echo_mcp.py")].concat(process.argv.slice(2)), { stdio: "inherit" });
child.on("error", (e) => {
  console.error("echo-mcp needs Python 3 on PATH (or set PYTHON=...): " + e.message);
  process.exit(1);
});
child.on("exit", (code) => process.exit(code === null ? 1 : code));