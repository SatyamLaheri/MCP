# Language support

| Language | Text search | Symbols | Imports and containment | Change impact |
|---|---|---|---|---|
| Python (`.py`, `.pyi`) | Yes | Yes | Yes | Candidate calls, inheritance, and imports |
| TypeScript (`.ts`, `.tsx`, `.mts`, `.cts`) | Yes | Yes | Yes | ? |
| JavaScript (`.js`, `.jsx`, `.mjs`, `.cjs`) | Yes | Functions, named function or class assignments, classes, and methods | Static ES module imports, re-exports, and symbol containment | ? |
| Other eligible text | Yes | ? | ? | ? |

Import records show the module specifier as written in the source. JavaScript computed imports, dynamic imports, and CommonJS require calls are outside the structured import coverage. Python impact results include evidence and uncertainty.

MCP uses local stdio. The server has been tested over stdio with VS Code Copilot and the official Python and TypeScript SDK clients. JavaScript-specific tool calls were verified with the TypeScript SDK client.
