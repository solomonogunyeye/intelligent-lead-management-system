# Brave sign-in owner verification and crash evidence

**Assessment date:** 2026-12-09 UTC. **Current audit result:** the reported full-Brave process exit remains undiagnosed; no Brave process or Windows crash artifacts were accessible. The current Streamlit sign-in code has AppTest coverage, but this is not Brave/Windows reproduction evidence.

**Status:** The sign-in layout and safe failure handling have automated Streamlit AppTest coverage. Source review of the current sign-in found standard Streamlit form/input submission, rerun, and static CSS/branding markup; no `components.html`, inline `<script>`, or custom browser JavaScript was found in the sign-in path. This does not rule out a Streamlit/Chromium/driver interaction. The reported full-Brave process exit was not reproducible in this Linux agent environment. No Brave executable, Windows process, Windows Event Viewer, or owner session is accessible here. No cause or fix is claimed. This guide collects evidence before attributing the browser exit to LEADLIFT.

## Before testing

- Keep LEADLIFT bound to `127.0.0.1`; do not set `LEADLIFT_SERVER_ADDRESS=0.0.0.0`.
- Use the existing owner checkout, virtual environment, database and OS credentials. Do not delete data, recreate the environment, bypass preflight or weaken Brave security settings.
- Close unrelated browser windows only if convenient; do not disable extensions or security features yet.
- Have PowerShell open in the LEADLIFT checkout. Keep it visible while testing; capture its output if LEADLIFT reports an error.
- Do not record or send passwords, database contents, customer records, credential exports, cookies or local-storage dumps.

## Owner sequence

Start the existing launcher:

```powershell
.\scripts\run_windows.ps1
```

In Brave, open exactly `http://127.0.0.1:8501`.

1. Confirm the LEADLIFT sign-in card renders. Refresh once and confirm Brave stays open.
2. Submit an intentionally invalid synthetic username/password. Confirm a generic sign-in error appears and the browser remains open.
3. If that succeeds, sign in once with the real administrator credentials already provisioned for this existing installation. Do not create/reset credentials for this test. Confirm the workspace appears.
4. Use **Sign out** and verify the sign-in page returns. Reload once and verify protected workspace content is not shown until sign-in again.
5. Keep PowerShell open; note whether it continues to show the server running when a browser window exits.

Stop LEADLIFT with Ctrl+C in the original PowerShell window. Do not repeat sign-in attempts rapidly.

## Record a crash occurrence

If the **entire Brave process** closes, record:

- Windows edition/build, Brave version (`brave://version`), and approximate local time including timezone.
- Which step immediately preceded exit (open, refresh, invalid submit, valid submit, post-login navigation, or logout).
- Whether all Brave windows/processes closed or only a tab/window; whether the LEADLIFT PowerShell process stayed alive.
- The last safe PowerShell output. Redact usernames, paths that identify the owner, tokens, and any customer data.
- Whether Brave showed a tab crash, GPU reset, or crash dialog before exiting.

Check Windows **Event Viewer → Windows Logs → Application** around that timestamp for an Application Error involving `brave.exe` or a Chromium crash handler. Note the faulting module and exception code, not dumps or memory contents. Reliability Monitor (`perfmon /rel`) can show the same application failure summary. If Brave crash reporting is enabled, use its built-in `brave://crashes` page before reproducing; do not upload a crash dump publicly. Do not change the crash-reporting/privacy setting merely for this test.

If a diagnostic console is desired, open DevTools (`Ctrl+Shift+I`) before the attempt and watch Console and Network. Capture only redacted status codes and error text—never request bodies, passwords, cookies, authorization headers, or full HAR files. If the process exits before DevTools evidence can be read, prioritize Event Viewer and the exact step/time.

## Distinguishing LEADLIFT from browser/environment failure

A generic failed sign-in response with the page still responsive points to a handled application/authentication result, not proof of a process crash defect. A Brave process exit with the server still running should be correlated with Windows crash evidence before assigning cause. If the owner has another already-installed Chromium-family browser, one controlled comparison using the same local page and synthetic invalid credentials can help narrow scope, but does not prove Brave compatibility. Do not install a browser or disable GPU acceleration, sandboxing, shields, or security protections as a workaround.

Submit only redacted observations. Do not send credentials, customer information, database files, browser profiles, cookies, local-storage data, or crash dumps.
