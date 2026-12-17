# ChatGPT Integration Reality

**Research checked:** 2026-12-17  
**Purpose:** Record platform constraints that materially affect Termux Bridge feasibility. Recheck official documentation before each release.

## 1. Three different connection paths

### A. Private custom MCP connection

OpenAI's current Help Center states:
- Custom MCP server connections/full MCP support are available for Business and Enterprise/Edu customers on ChatGPT web.
- Custom MCP servers cannot be connected on mobile ("No - web only").
- A custom server is connected through a public HTTPS MCP endpoint or supported Secure MCP Tunnel.
- Workspace roles and permissions control who can create, test, and publish private custom connections.

This is the private development/test route. It is suitable for testing Bridge on an eligible web workspace, but it is not available as a direct custom-MCP connection in the ChatGPT Android app.

### B. Public Plugin Directory app

OpenAI's current Help Center says the Plugins Directory is visible across ChatGPT plans, while installing and invoking a specific plugin/app depends on plan, workspace, role, surface, region, and the included app's capabilities. Apps are now discoverable through the Plugins Directory; older "App Directory" wording may still appear in developer submission material.

This gives Termux Bridge a second route: finish the product, satisfy security/privacy/reliability requirements, submit the ChatGPT app/plugin for review, and—only after approval and publication—install it from the directory and test it on the owner's account. No submission has been made, no listing exists, and directory approval/mobile compatibility are not guaranteed.

Important distinction:
- Directory visibility does not guarantee that this specific app can be connected or invoked on every plan or surface.
- Public listing does not override the explicit "custom MCP servers: web only" limitation.
- A published Apps SDK app may have different surface support from a private custom MCP connection; this must be verified with the actual published app.
- Do not claim Android Go support until the published app is visible, installable, and its tools successfully execute from the ChatGPT Android app.

### C. OpenAI API agent

The Responses API supports remote MCP and Secure MCP Tunnel. A separately developed API-powered agent can call Bridge tools. It requires API credentials and separate API billing; it is not the user's ordinary ChatGPT Android conversation and is not a substitute for the public plugin test the owner requested.

## 2. Practical plan for Termux Bridge

1. Build the provider-neutral Core, device companion, secure connectivity, and OAuth-protected Streamable HTTP MCP gateway. The gateway code is now implemented; external OAuth provider configuration and hosted acceptance are still open.
2. Test local Core and device execution with protocol clients. Current GitHub Actions run #401 passed 165 unit tests per Python 3.11–3.13 and the MCP SDK integration suite; this is not Android device validation.
3. If an eligible Business/Enterprise/Edu web workspace is available, privately connect and test the MCP server through ChatGPT web. A ChatGPT Go account cannot use the private custom-MCP connection path described in the Help Center.
4. Configure an external OAuth 2.1 provider that supports ChatGPT's PKCE/client-identification flow, deploy the gateway on a public HTTPS domain, and complete security, privacy, UX, and operational release gates. Draft legal pages exist but are not yet reviewed or published.
5. Submit the finished ChatGPT app/plugin for public review.
6. After approval/publication, install it from the Plugins Directory on the owner's ChatGPT account.
7. Test the published app in ChatGPT web and Android separately; record plan, app version, platform, available tools, and results.
8. If Android Go cannot install or invoke the published app, report that as a platform limitation—not a Bridge runtime failure—and keep the web route available.
9. Re-test after OpenAI changes mobile support or plugin/app availability.

## 3. What this means for the owner

The owner uses ChatGPT Go on Android. The private custom-MCP path is not available on Go and custom MCP connections are web-only. The public Plugins Directory route is separate; visibility across plans does not guarantee this particular app can be installed or invoked on Go/Android. The app has not been submitted or published. The final mobile test must happen with an approved listing on the actual account.

## 4. Official sources

- OpenAI Help Center — Connecting custom MCP servers in ChatGPT: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- OpenAI Help Center — Apps in ChatGPT / Plugins Directory availability: https://help.openai.com/en/articles/11487775-connectors-in-chatgpt
- OpenAI Help Center — What is ChatGPT Go?: https://help.openai.com/en/articles/11989085-what-is-chatgpt-go
- OpenAI Help Center — Building with the Apps SDK: https://help.openai.com/en/articles/12515353-building-with-the-apps-sdk
- OpenAI Developers — Add custom MCP server: https://developers.openai.com/api/docs/guides/custom-mcp-server
- OpenAI Developers — MCP servers / Responses API: https://developers.openai.com/api/docs/guides/tools-connectors-mcp

This is an engineering feasibility record, not a guarantee of future availability, app approval, or legal interpretation.
