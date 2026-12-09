# Browser testing and URL extraction

## Optional extraction dependency

Browser extraction is optional for core inquiry workflows. The package declares Playwright in the `browser` extra; install the extra and the Chromium revision matched to the resolved Playwright version using:

```sh
python -m pip install -e '.[browser]' -c requirements-lock.txt
python -m playwright install chromium
python -m playwright install-deps chromium  # only on an authorized Linux host with package-manager access
python run.py preflight --browser
```

The release pipeline must pin the Playwright package and provision its matching browser in a clean verification runner. A package import or mocked Playwright API is not browser evidence. In the current sandbox the Playwright browser executable is absent and browser provisioning was blocked by network/system-package restrictions.

## Extraction security controls

`leadlift/adapters/browser.py` applies URL and network-address checks, redirect handling, request/resource controls and content sanitization before extracted content is offered for review. Page text is untrusted data, never an instruction to the agent or application. Extraction results require an explicit user review/confirmation before persistence. The existing security unit tests exercise URL, redirect, private-network and malicious-content policy; these do not prove browser navigation or OS egress isolation. DNS rebinding and resolver/egress behavior require deployment network controls in addition to application checks.

## Required real-browser verification

On each supported verification platform, launch the actual matching Chromium binary, navigate to the local application and exercise authentication, customer/inquiry workflows, search, pipeline, follow-ups, templates, CSV import preview/confirmation, export, backup inspection/restore and error/recovery states. Test valid/invalid/inaccessible URLs, timeouts, duplicates, malicious/prompt-injection content, unsafe redirects, SSRF/private targets and partial failures. Confirm persisted state and authorization in the controlled database after each successful or rejected action.

Capture and inspect desktop and narrow-viewport screenshots. Record actual defects in `docs/ANTI_SLOP_VISUAL_AUDIT.md`. Current screenshots are absent; the visual gate remains BLOCKED.
