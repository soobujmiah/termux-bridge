# ChatGPT App, Plugin, and Distribution Strategy

**Status:** Strategy only. Provider requirements and availability must be rechecked before each release.

## Product priority

ChatGPT is the primary user experience. An App/Plugin integration is one connection and distribution mechanism—not the product's purpose. Bridge Core remains provider-neutral and can serve other compatible clients through adapters.

## Current ChatGPT integration reality (checked 2026-12-16)

OpenAI's current Help Center says:
- custom MCP server connections and full MCP support are available on ChatGPT Business and Enterprise/Edu on ChatGPT web;
- custom MCP servers cannot be connected on mobile ("web only");
- a custom server must be reachable through a public HTTPS MCP endpoint or supported Secure MCP Tunnel;
- workspace roles and permissions govern who can create, test, and publish custom connections;
- App Directory submissions are accepted through the Apps SDK flow, but submission/approval and client-surface availability are provider-controlled.

A public directory listing is not a workaround or guarantee of Android mobile custom-MCP access. Verify every target surface independently.

## Integration tracks

### Track A — Direct ChatGPT integration (primary)
Build a ChatGPT-compatible MCP provider adapter, tool descriptions, auth, approval-aware behavior, and onboarding. Validate first on an eligible ChatGPT web workspace. Keep mobile availability marked unsupported until OpenAI explicitly documents and testing confirms it.

### Track B — OpenAI API agent (interim, separate)
Responses API supports remote MCP and Secure MCP Tunnel. A project-owned API agent can use Bridge tools and prove the phone-compute workflow. This is a separate application, requires API credentials, and incurs API billing independently of a ChatGPT subscription. It is not direct tool access from the user's regular ChatGPT Android conversation.

### Track C — Other MCP clients (universal)
Local stdio clients and compatible remote clients validate provider neutrality and interoperability. They are not substitutes for the primary ChatGPT acceptance gate.

## Distribution checklist

Before submission: verify current Apps SDK and App Directory requirements; confirm supported surfaces; publish privacy policy and terms; review tool side effects; verify authentication and revocation; complete security testing; provide clear pairing/disconnect UX; and record approval status. Never claim submission or approval before it occurs.

## Hosting choices

- Maintained relay: easier onboarding, but creates availability, security, cost, and privacy obligations.
- Self-hosted relay/tunnel: more owner control, more operational burden.
- Local-only MCP: simplest privacy model, limited to compatible local clients.

Device-side policy remains authoritative in every model. Never expose a raw shell.
