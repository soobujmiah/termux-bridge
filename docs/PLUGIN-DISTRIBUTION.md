# ChatGPT Plugin / Apps SDK Distribution and Release Strategy

**Status:** Required post-development release path; no app has been submitted or approved.

## Product priority

ChatGPT is the primary user experience. A Plugin Directory listing is the intended installation and distribution path after development. It is not the product's purpose: the actual product is the Android compute gateway. Bridge Core remains provider-neutral and can serve other compatible clients.

## Current platform facts (checked 2026-12-16)

- OpenAI's Help Center says the Plugins Directory is visible across ChatGPT plans.
- Installing or invoking a specific plugin/app depends on plan, workspace, role, supported surface, region, and the app's underlying capabilities.
- Custom MCP server connections/full MCP support are documented for Business and Enterprise/Edu on ChatGPT web; custom MCP servers cannot be connected directly on mobile ("web only").
- Apps SDK apps use MCP and can be submitted for review and publication. Publication is subject to OpenAI's review and current developer requirements.
- A public listing is not a guarantee that the app's tool capabilities are available in the Android app or on ChatGPT Go.

## Release tracks

### Track 1 — Development and private verification
1. Build Bridge Core and device Companion.
2. Implement the ChatGPT Apps SDK/MCP adapter and production authentication.
3. Validate local Core/protocol behavior.
4. If eligible workspace access is available, connect the remote MCP endpoint privately in ChatGPT web and test it.
5. Do not require the owner to buy a higher plan just to complete local Core development; record private ChatGPT web testing as a separately gated capability.

### Track 2 — Public Plugin Directory submission (owner's preferred fallback)
After the product is implemented and release gates pass:
1. Prepare the Apps SDK app package and production MCP endpoint.
2. Complete security review, privacy policy, terms, support/contact, data handling disclosures, and tool side-effect descriptions.
3. Verify OAuth/authentication, pairing, revocation, uptime, rate limits, logging redaction, and incident response.
4. Prepare demo/test instructions, screenshots or other materials required by the current submission workflow.
5. Submit through the current OpenAI developer app submission process.
6. Wait for review; address feedback and resubmit if required.
7. Do not claim approval or availability until the official status confirms it.

### Track 3 — Install and test the published app
After approval and listing:
1. Open the Plugins Directory in the owner's ChatGPT account.
2. Find the published Termux Bridge listing and inspect plan/surface requirements.
3. Install/connect it and complete its authentication/pairing flow.
4. Start a new chat and invoke the plugin using its listed name or tools menu.
5. Run read-only status/capability checks first.
6. Test a harmless scoped filesystem read and a controlled command in an approved workspace.
7. Test approval prompts, cancellation, job output, and artifact retrieval.
8. Repeat on ChatGPT Android (Go account) and ChatGPT web separately.
9. Record whether the listing is visible, installable, invocable, and whether each tool works on each surface.

If the published app cannot be installed or invoked on Android Go, classify it as a plan/surface availability limitation. Do not weaken device security or expose a raw shell to work around it.

## Other integration routes

- **Private custom MCP:** useful for web development/testing on eligible Business and Enterprise/Edu workspaces; not direct mobile custom-MCP access.
- **OpenAI API agent:** optional separate application, with separate API billing. It can validate end-to-end device execution but is not equivalent to the owner's ChatGPT app workflow.
- **Other MCP clients:** useful for universal interoperability, not a substitute for published ChatGPT app testing.

## Hosting choices

- Maintained relay: easier onboarding but creates uptime, security, cost, and privacy responsibilities.
- Self-hosted relay/tunnel: more owner control and more operational burden.
- Local-only MCP: smallest remote attack surface, but limited to compatible local clients.

The Android device initiates outbound connectivity. Device-side authorization remains authoritative in every model. Never expose a raw shell or unauthenticated listener.
