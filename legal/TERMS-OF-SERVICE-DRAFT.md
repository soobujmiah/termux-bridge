# Termux Bridge Terms of Service (Draft)

**Status:** Engineering draft only. Obtain legal review and complete operator identity, governing law, contact and dispute terms before public release.

**Effective date:** To be set before launch  
**Service operator:** To be identified before launch

## 1. Acceptance and service description

These terms govern use of Termux Bridge, its MCP gateway, relay service, and Android device agent. Termux Bridge routes authorized tool requests to a Native Termux environment controlled by the device owner.

The service is provided as a developer tool. Features, compatibility, availability, and supported ChatGPT surfaces may change.

## 2. Eligibility and account security

You must be legally able to enter these terms and must use an OAuth account you control. Keep your identity-provider credentials and device-owner controls secure. You are responsible for activity authorized through your account and any client/device grants you create.

## 3. Device ownership and authorization

Only pair devices you own or are explicitly authorized to administer. The device owner controls whether remote clients may access the device. Server-side grants do not override device-local policy, and device-local grants do not authenticate a ChatGPT user.

Do not attempt to bypass revocation, Android application sandbox restrictions, policy controls, or other security boundaries.

## 4. High-impact terminal permissions

Native Full Access is a broad trust grant. It allows shell commands to use the permissions available to the Termux Android application user. Commands may install packages, read or change files, delete data, start or stop user processes, and perform other actions within those permissions.

You are responsible for reviewing the requested operation, granting access only to trusted clients, maintaining backups, and disabling Full Access when it is no longer needed. Termux Bridge does not provide root access or guarantee recovery from destructive commands.

## 5. Acceptable use

You may not use the service to:
- Access devices, networks, accounts, or data without authorization.
- Deploy malware, credential theft, destructive payloads, or unauthorized surveillance.
- Evade security controls or violate applicable law.
- Interfere with the service, overload relay infrastructure, or attempt to access another user's device.
- Process data in a way that violates privacy, confidentiality, intellectual-property, or contractual obligations.

## 6. Third-party services

The service may depend on ChatGPT/OpenAI, an external OAuth provider, hosting providers, DNS/TLS services, and other infrastructure providers. Their own terms and policies apply. The operator does not control third-party availability or policy changes.

## 7. Availability and data

The service is provided on an as-available basis. Requests may expire, fail, or be marked interrupted. A request is not automatically re-executed after uncertain delivery. You are responsible for checking job state and verifying the effects of commands.

Relay databases may temporarily store request arguments and bounded results. Review the Privacy Policy and deployment-specific retention settings before sending sensitive information.

## 8. Intellectual property and open-source components

The project source code and third-party dependencies are subject to their respective licenses. A project license must be selected and published before the software is distributed as a public release. These draft terms do not grant rights beyond the applicable software licenses.

## 9. Disclaimer and limitation of liability

To the maximum extent permitted by applicable law, the service is provided without warranties of uninterrupted availability, fitness for a particular purpose, or error-free execution. The operator is not responsible for data loss, device damage, service interruption, unauthorized access caused by compromised credentials, or commands that the user or an authorized client chooses to execute.

The final public terms must include jurisdiction-specific limitations and consumer-law provisions reviewed by qualified counsel.

## 10. Suspension and termination

The operator may suspend access to protect users, devices, infrastructure, or legal compliance. You may stop the device agent, revoke client/device grants, disable Full Access, or disconnect the OAuth app.

## 11. Changes and contact

The operator identity, governing law, dispute process, support contact, and final liability language must be completed before publication.

**Support contact:** To be configured before launch.
