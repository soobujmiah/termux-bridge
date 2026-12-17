# ADR 0003: Plugin Directory Release and Owner-Account Testing

- Status: Accepted by project owner
- Date: 2026-12-16
- Decision owner: Project owner

## Context

The project owner instructed the team to proceed with the Termux Bridge product and, if no direct integration path is available during development, complete the development first, arrange a ChatGPT Plugin/Apps SDK release, then install the published integration from the Plugins Directory and test it in their ChatGPT account.

OpenAI's current documentation distinguishes private custom MCP connections (web-only) from the Plugins Directory, which is visible across plans but has per-app plan, workspace, role, region, and surface restrictions.

## Decision

1. Continue building Termux Bridge as ChatGPT-first with a provider-neutral Core.
2. Do not stop development solely because direct custom MCP setup is unavailable in the owner's Android app.
3. Implement the ChatGPT Apps SDK/MCP provider adapter as a first-class deliverable.
4. Use private ChatGPT web custom-MCP testing when eligible workspace access exists; do not make purchasing a higher plan a prerequisite for Core development.
5. After implementation and release/security gates, submit the app/plugin through the current OpenAI submission process.
6. After approval and publication, install/connect the listing from the Plugins Directory using the owner's own ChatGPT account.
7. Test the published app on ChatGPT web and Android Go separately. Verify listing visibility, installation, tool invocation, device pairing, safe reads, approved execution, job control, and artifact return.
8. Treat mobile Go support as unverified until the published app is actually installable and its tools work in the Android app.
9. If mobile installation/invocation is blocked by plan or surface policy, document that result as a platform limitation. Do not bypass it by weakening Bridge security or exposing an unrestricted shell.
10. Keep API-agent validation optional and clearly separate from the published ChatGPT app route.

## Consequences

The roadmap includes dedicated submission, approval, listing, owner installation, and end-to-end testing phases. Public app approval is not guaranteed and remains subject to OpenAI review. Directory visibility across plans does not guarantee every plugin is usable on every plan or client surface.

## Acceptance

The published listing must be installed from the Plugins Directory on the owner's account, then tested against a real paired Android device. Results must distinguish web and Android Go. A web-only pass cannot be reported as mobile success.
