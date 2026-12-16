# Contributing

Termux Bridge is ChatGPT-first in product experience and provider-neutral in its execution architecture. Documentation and owner approval precede runtime implementation.

## Before proposing changes

- Read product spec, architecture, ChatGPT integration reality, compute capabilities, security, MCP API, and Ternux integration contract.
- Preserve Ternux ownership of guests, desktops, displays, GPU configuration, and managed services.
- Keep provider-specific behavior in adapters; keep device policy in Bridge Core.
- Do not add root assumptions, implicit SD/shared-storage access, public listeners, or silent installs.
- Do not invent Ternux commands or undocumented JSON fields.
- Do not claim ChatGPT mobile compatibility without official support and device-level acceptance evidence.
- Separate OpenAI API-agent tests from direct ChatGPT app integration tests.
- Include positive and negative tests, security/privacy impact, evidence, and documentation updates.

## Pull request expectations

Include problem statement, scope, provider/surface compatibility, supported environments and versions, side effects, exact test evidence, documentation updates, and migration/rollback notes.

Never include real tokens, private keys, personal file contents, or unredacted device logs.
