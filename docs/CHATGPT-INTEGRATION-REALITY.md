# ChatGPT Integration Reality

**Research checked:** 2026-12-16  
**Purpose:** Record platform constraints that materially affect Termux Bridge feasibility. Recheck official documentation before each release.

## Current documented support

OpenAI Help Center's "Connecting custom MCP servers in ChatGPT" states:
- Custom MCP server connections/full MCP support are available for Business and Enterprise/Edu customers on ChatGPT web.
- Custom MCP servers cannot be connected on mobile ("No - web only").
- ChatGPT connects to a public HTTPS MCP endpoint or a supported Secure MCP Tunnel.
- Workspace roles, permissions, authentication, and publishing controls apply.

This means the user's ChatGPT Android/Go app cannot currently be treated as a supported custom-MCP host. A local MCP process, SSH server, or open phone port does not automatically register tools in ChatGPT. Tool availability is controlled by the ChatGPT product surface and its configured integrations.

## Apps SDK and directory

The Apps SDK uses MCP to build ChatGPT apps and supports submission to the App Directory. Submission acceptance and individual feature availability remain provider-controlled. A public listing is not evidence that custom MCP can be connected from Android mobile. Check surface-specific support before promising availability.

## Separate OpenAI API path

OpenAI's Responses API supports remote MCP servers and Secure MCP Tunnel for private/local MCP services. This enables a separately developed API-powered agent to call Bridge tools. It requires API credentials and incurs API usage costs separately from ChatGPT subscription access. It is not the same as adding tools to an ordinary ChatGPT Android conversation.

## Bridge strategy

1. Keep ChatGPT as the primary product experience and acceptance target.
2. Validate eligible ChatGPT web integration when access is available.
3. Do not claim direct Android app integration until official support and real testing exist.
4. Optionally use an API-powered agent as an interim device-execution proof only with owner approval and clear labelling.
5. Keep Core and MCP contracts provider-neutral for future clients.
6. Treat local stdio tests as Core/protocol tests, not ChatGPT product acceptance.

## Official sources

- OpenAI Help Center — Connecting custom MCP servers in ChatGPT: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- OpenAI Help Center — Building with the Apps SDK: https://help.openai.com/en/articles/12515353-building-with-the-apps-sdk
- OpenAI Developers — MCP servers / Responses API: https://developers.openai.com/api/docs/guides/tools-connectors-mcp
- OpenAI Developers — Add custom MCP server: https://developers.openai.com/api/docs/guides/custom-mcp-server

This document is an engineering feasibility record, not a guarantee of future availability or legal interpretation.
