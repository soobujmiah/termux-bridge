# Contributing

This project is documentation-first. Do not implement runtime behavior until the owner reviews the specification and security model.

## Before proposing changes

- Read product spec, architecture, security, MCP API, and Ternux integration contract.
- Preserve Ternux ownership of guests and services.
- Do not add root assumptions, implicit SD access, public listeners, or silent installs.
- Do not invent Ternux commands or undocumented JSON fields.
- Include tests for allowed and denied behavior.
- Update docs when tools, permissions, transport, schemas, or side effects change.

## Pull request expectations

Include problem statement and scope, security/privacy impact, supported environments and versions, exact test evidence, documentation updates, and migration/rollback notes.

Never include real tokens, private keys, personal file contents, or unredacted device logs in issues or pull requests.
