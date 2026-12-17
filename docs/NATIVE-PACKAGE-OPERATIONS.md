# Native Termux package operation safety

The Native APT helpers in this branch are planning and evidence components only.
They do not install, remove, purge, refresh, download, or execute installer scripts.

## APT source and index evidence

- `native_apt_sources` parses explicitly supplied one-line `.list` and Deb822
  `.sources` files. Disabled Deb822 stanzas and non-HTTPS entries are ignored.
- `apt-get indextargets` output can be parsed as Deb822 and mapped using the
  exact URI, suite, component, and architecture tuple.
- A mapping is accepted only when exactly one target matches. The target filename
  must be absolute and must not contain traversal segments.
- The resulting filename is evidence for the next step, not proof of trust. The
  matching InRelease must still pass local-keyring gpgv verification and its
  exact signed SHA256 entry must match the cached index bytes and size.
- APT source parsing and index-target mapping are not yet wired into the
  dependency resolver's plan digest. Therefore all dependency plans remain
  approval-ineligible.

## Operation previews

`preview_apt_operation` supports only `install`, `remove`, and `purge`.
It invokes `apt-get -s` (simulation) and never calls `pkg` or a mutating APT
command. Purge explicitly warns that package configuration is removed. These
previews remain blocked pending cryptographic repository provenance and a trusted
owner confirmation UI.

Native Termux `pkg` is a frontend over Termux's package infrastructure; it is
not treated as an unrelated repository or silently substituted for Debian APT.
The currently implemented APT simulation does not claim to support every
`pkg`-specific behavior or option.

## External installer scripts

`plan_external_installer` accepts HTTPS URLs only and can record a pinned SHA-256
or signer fingerprint. It does not fetch, inspect, or execute the script. An
unpinned URL is explicitly unverified. A future implementation must download to
a private staging area, enforce size/time limits, inspect the complete content,
verify a trusted checksum/signature, produce a side-effect manifest, and require
local owner approval. Direct `curl | sh` and `wget | sh` execution are forbidden.

## Current gate

No operation is approval-eligible. No device-side command, package mutation,
network service, reboot, or shared-storage scan is performed by these helpers.
