# TCT-004 isolated A2UI feasibility

Fixture-only; do not use for real research. See [report](../../docs/feasibility/a2ui-report.md). The official renderer and Python SDK passed the narrow Windows fixture tests (developer-provided transcripts, 2026-12-08). The Node semantic gate and loopback API also passed without third-party packages. See report for remaining limitations and coordinator-approved, exact-revision fixture-only security exception. Do not expose this server or deploy it.

## Windows / PowerShell

From the repository root (use a separate worktree):
```powershell
git fetch origin
git worktree add -b local/TCT-004-review D:\Projects\vsph-leads-TCT-004 origin/tct/TCT-004-a2ui-feasibility
Set-Location D:\Projects\vsph-leads-TCT-004\prototypes\a2ui
node --version
npm run check
npm test
node benchmark.mjs
node server.mjs
```
In another terminal in the prototype directory run `node test_api.mjs`. Stop the server with Ctrl+C.

## Official integration

Review registry metadata before installing; do not silently replace pins or run installs in the root repository. The npm versions were verified on Windows after initial registry access was blocked in the agent environment. Vite 6.4.6 was tested after patching; use the published lockfile with npm ci --ignore-scripts. Clean-install regression verification passed on Windows at the final combined revision; see report.
```powershell
npm view @a2ui/react@0.17.0 version license peerDependencies
npm view @a2ui/web_core@0.17.0 version license
npm ci --ignore-scripts
npm audit
npm audit --omit=dev
npm run build
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-sdk.txt
.\.venv\Scripts\python.exe sdk_probe.py
.\.venv\Scripts\python.exe -m pip install playwright==1.57.0
.\.venv\Scripts\python.exe -m playwright install chromium
npm run start
```
Open http://127.0.0.1:8766 in a browser. In a second terminal:
```powershell
.\.venv\Scripts\python.exe test_browser.py
Get-ChildItem dist\assets -File | Select-Object Name,Length
```
If any candidate dependency is unavailable, stop and record the error. Do not treat fallback as successful official rendering. The lockfile is committed within this prototype; review any future lockfile changes. Browser tests generate local PNGs; none are claimed here. No real model calls or credentials are required. Both npm audits report the residual Zod advisory (four affected dependency entries); do not run npm audit fix --force or force incompatible major overrides. Vite advisories cleared after the 6.4.6 upgrade.

## Scenarios

Select Research plan or Lead comparison. Switch Presentation between generated, disabled and the simulated failure states. The form only confirms an in-memory draft, capped at three candidates and zero requests. The generated view uses the official renderer and trusted fixture components; conventional React is the fallback. The API never starts research. The standalone Node tests exercise the gate even without a frontend build. The server is loopback-only and is not a production authentication boundary.
