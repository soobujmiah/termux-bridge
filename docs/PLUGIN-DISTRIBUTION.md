# Plugin Distribution and Publishing Strategy

**Status:** Strategy only; recheck provider requirements before submission.

## Separate deliverables

### Device Companion
Installed by the device owner in Native Termux. Executes local work and holds device-side permissions.

### AI Client Plugin
Installed by a user in an AI client. Exposes supported Bridge tools and connects to a paired device through supported authenticated transport.

Installing the client plugin does not install software on Android and does not itself grant device access.

## Local testing

Before public listing:
1. Run local MCP server over stdio.
2. Test with MCP Inspector and at least one production MCP client.
3. Verify schemas, errors, approvals, job behavior, and environment isolation.
4. Test on a real Termux device.
5. Test relay separately with test identities and non-production credentials.

Never assume ChatGPT mobile supports custom MCP connections. Provider plans, clients, and surfaces differ. Verify official current documentation and account eligibility before promising compatibility.

## Public distribution goal

The goal is a provider-approved public Plugin Directory listing where available. Approval is not guaranteed. Requirements may include production HTTPS MCP endpoint, supported transport/authentication, verified developer ownership, privacy policy, terms, tool descriptions and disclosures, demo/testing evidence, security review, and provider approval.

Submission format, transport, review process, and client availability are provider-controlled and may change. Capture current official requirements in a dated checklist for every submission.

## Hosting models

- Maintained project relay: easiest onboarding, but creates hosting, security, availability, and privacy responsibilities.
- Self-hosted relay: user control, but requires deployment and maintenance.
- Local-only MCP: lowest infrastructure/privacy exposure, but requires a compatible local client.

Never expose a raw device shell to the internet. Device-side authorization remains authoritative.

## Onboarding

Install client plugin; install Companion from verifiable release; generate one-time pairing code locally; complete pairing; review device identity, capabilities, and permission mode; start Safe; grant capabilities individually.

## Trust and branding

Disclose that the plugin can request actions on a paired user's device. Describe side effects and permissions, publish security contact/reporting details, and provide disconnect/revoke.
