# Agent Plugins and MCP consumer contract

Use this contract to prove one useful workflow in one identified client. It
does not create a hosted service, install an agent, publish a plugin, change
access, or certify a host. Keep each product's existing issue and writer.
The completion gate covers an MCP-enabled plugin or direct MCP connection.
A skills-only package can use the package baseline and record MCP coverage
as not applicable, with its skill-execution acceptance tracked separately.

## Keep four records separate

| Record | What it proves |
| --- | --- |
| Published documentation | A vendor describes a supported format or transport |
| Package validation | Frozen package bytes satisfy selected structural checks |
| Protocol harness | A deterministic client exchanges MCP messages |
| Actual client receipt | A named installed assistant completes the user's workflow |

A passing protocol harness, provider API call, alias, installed executable,
directory listing, or successful upload is insufficient for the last row.
Record unsupported or inaccessible coverage as unknown, blocked, or justified
not applicable. Use one receipt per product, package version, client runtime,
transport, and protocol revision.

## Portable package baseline

[Agent Plugins 1.0.0](https://agent-plugins.org/specification) separates the
portable package from client extensions. Keep a single root `plugin.json`,
a fixed `skills/` directory when used, and root `mcp.json` when used.
A registry `server.json` and a client-specific dot-directory manifest serve
different contracts. Preserve existing wrappers when adding the portable pair.

For the [manifest](https://agent-plugins.org/plugin-authors/manifest), validate
the canonical schema identifier, allowed fields, types, and name. Producers
should emit valid closed-schema objects. Client loading has specified
non-fatal exceptions: an unknown root field or a non-object `extensions`
does not, by itself, justify rejecting an otherwise valid package.

[Discovery rules](https://agent-plugins.org/client-implementers/loading-and-discovery)
require local schema selection, fixed component locations, bounded resolved
package paths, and isolated component failures. Missing optional components
are valid absence. Discover immediate skill children; validate their
`SKILL.md` using the separate [Agent Skills specification](https://agentskills.io/specification).
Do not download schemas while a host loads the package. Pin validation inputs
during CI setup instead.

For [MCP configuration](https://agent-plugins.org/plugin-authors/mcp-servers),
record the declared transport. `stdio` has one executable token and separate
arguments. The default working directory is the package root. Clients supply
`PLUGIN_ROOT` and writable, persistent `PLUGIN_DATA`; only their defined
placeholders are portable. Remote URLs use HTTPS outside loopback. Package
headers and environment values are visible configuration, never credentials.
Authorization is client-managed. Legacy SSE support is optional.

Structural validation does not prove runtime containment, dependency
availability, permissions, skill selection, or a successful MCP call.
Use the [client checklist](https://agent-plugins.org/client-implementers/conformance)
for the applicable host behavior; do not claim universal conformance from
one package test.

## Protocol revision is part of the receipt

[MCP versioning](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
distinguishes modern, legacy, and dual-era implementations. Modern
`2026-07-28` requests carry protocol metadata per request; legacy
`2025-11-25` and earlier use initialization. A dual-era implementation can
serve either. Record the revision actually used for this trial.

Do not require `initialize` for every client. Do not label an initializer-only
harness a modern-protocol test. Record discovery/version selection, the
declared transport, the selected server version, and an actual useful tool
result. Test fallback only when the product claims it, using isolated
fixtures and the transport's documented behavior.

## Small acceptance sequence

Run in an isolated temporary profile or the already admitted test surface.
Never attach personal account data merely to establish compatibility.

| Check ID | Acceptance evidence |
| --- | --- |
| `package` | Immutable source revision; exact distributed package or sanitized connection-config digest; correct format and version |
| `access` | Existing client entitlement and explicit scope; no new billing or widened credentials; public/synthetic test data |
| `install` | Actual client installs or connects through its documented user path; record imported components and omitted ones |
| `discovery` | Correct transport and protocol era; advertised tools match the package and intended restricted capability |
| `workflow` | A direct request and a follow-up use real tools and produce the promised useful result |
| `recovery` | An empty result and an expected unavailable/invalid-identifier case are understandable; retry preserves the user's input |
| `uninstall` | Disable/remove this test installation; restore the prior configuration and confirm its connection/process stopped; preserve user data |
| `source_to_runtime` | Bind the previous and current surface versions to package/build/deployment evidence; verify the bytes or snapshot actually served |

A scenario should identify the user, input, observable result, and stop point.
Examples: find one public workflow and its provenance; review one synthetic
job with source and unknown eligibility preserved; inspect an existing
synthetic run receipt. Stop before sending messages, submitting applications,
starting a model-backed run, or changing production.

For hosted trials, use an already approved public read-only endpoint or
explicitly admitted private connection. Localhost is not a cloud endpoint.
A new tunnel, public registration, account consent, or deployment remains a
separate operation. A successful HTTP response or public homepage does not
prove the candidate package was loaded.

Keep local package, hosted service, website/demo, catalog, and registry versions
separate. Different lifecycles may legitimately have different versions. A
consumer receipt must explain its own source-to-runtime relationship, not
force every number to match.

## Receipt format and checker

The fixtures are examples, not actual compatibility receipts. Start with
`fixtures/agent-plugin-receipts/documented-only.json`, replace every unknown
with observed evidence, and retain the appropriate `kind`. Store real
transcripts and private account details privately. A public receipt should
contain only safe evidence references and digests.

```sh
python3 scripts/check_agent_plugin_receipt.py path/to/receipt.json
python3 scripts/check_agent_plugin_receipt.py path/to/receipt.json --require-complete
python3 -m unittest discover -s tests -p 'test_agent_plugin_receipt.py' -v
```

The first command validates partial bookkeeping too; exit zero means valid
structure and internally consistent claims. The complete gate additionally
requires `kind=actual_client`, `result=verified`, all eight passing checks,
known versions/digests, and a distinct reviewer with evidence. It rejects
documented, simulated, blocked, and protocol-harness results. No network,
subprocess, model, or package code is invoked.

Explicit missing or pending labels, including labels with reasons, remain
unknown after Unicode and whitespace normalization. The same rule applies
to check and review evidence references. Honest partial records remain valid
bookkeeping; they cannot satisfy the completion gate.

The checker cannot authenticate a transcript or detect an invented reviewer.
An independent reviewer must inspect the referenced source, installed copy,
tool result, and cleanup evidence. Tests of this checker are not tests of an
external assistant.

The JSON uses explicit nulls for unknown metadata. Every check carries
`status`, `evidence`, and `reason`; `pass`/`fail` need an evidence
reference, and `blocked`/`unknown`/`not_applicable` need a reason.
`surface` identifies where the assistant integration is loaded: a local
client or a hosted client, with either a plugin or a direct MCP connection.
A desktop client connecting to a remote server is still a `local_*` trial;
an HTTPS URL does not prove that a cloud assistant can use it.
Plugin surfaces require `artifact.format=agent_plugins_1.0.0` or
`client_specific`. Direct MCP surfaces require `mcp_configuration`.
A working direct connection does not prove that any plugin was installed.
`protocol.era` describes the selected trial, so use `modern` or
`legacy`, even when the client itself is dual-era. An entirely
non-applicable package remains documented with a reason and cannot pass the
MCP completion gate.

Keep the product-specific client matrix in the product repository. Do not
publish private coordination records in this shared contract.

## Integration

This repository owns the generic receipt contract and its deterministic
checker. Product repositories own packages, scenario fixtures, host trials,
and adoption. Reuse the existing client wrappers and server implementation.
An optional CI caller can run this checker from a reviewed immutable pin; it
must not silently turn absent receipts into a green compatibility claim.
The normal shared workflow release and consumer-pin process still applies.
