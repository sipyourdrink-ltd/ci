# Accessibility acceptance contract

Use one common evidence format and keep each product's implementation and release owner. The target for web content is **WCAG 2.2 AA**. This starter contract covers named journeys and checks; passing it is not certification or proof of complete WCAG coverage.

The machine-readable case list is [accessibility-v1.json](../contracts/accessibility-v1.json). [The checker](../scripts/check_accessibility_receipt.py) validates the record's structure and claim boundaries. It does not run a browser, verify linked evidence, inspect a production site or authenticate an observer.

## Start with one useful journey

For each product surface, record a separate candidate revision, observed revision, version, artifact digest and URL. Keep source, preview and production evidence distinct.

| Order | Surface and minimum useful journey | Separate acceptance |
| --- | --- | --- |
| 1 | Hireex app and synthetic demo: find a job, understand why it matches and what remains unknown, save/reopen it, then recover from an error | Website installation path: identify the supported platform, inspect/copy the exact instructions, install the advertised artifact and obtain a useful result |
| 2 | Bernstein CLI: inspect a bounded status/result and read its receipt; web site/demo: reach and understand the equivalent result | Plain terminal output and actual screen-reader use; a web screenshot does not establish CLI accessibility |
| 3 | Patefona website/player: select a channel and tone, play/pause, change volume/mute, recover and return | Real playback/device checks remain distinct from synthetic browser fixtures |

Use synthetic data for the Hireex demo. A match explanation must preserve unknown location, eligibility and evidence; an attractive score cannot replace the explanation. Saving and reopening should preserve the selected item, search and filters. An error must offer a clear next action and preserve input.

A static landing page and an installed app need separate receipts even when they share components. A component fixture proves only that component's behavior. Each product owner selects the actual routes, controls, existing test fixtures and supported languages. Do not create a second source of truth or a second deployment.

## Reuse small components

Prefer native buttons, links, inputs, fieldsets and labels. Preserve each product's existing tokens, focus styles, status/recovery components, reduced-motion rules and icons. Pin any shared source and vendor the required files with digests so public CI can verify them offline.

Do not inject a global accessibility overlay, force a new framework, or substitute a broad UI rewrite for a failing journey. A shared control must preserve the product's state transitions. For example, changing a receiver's radio selection while stopped must not start audio, and moving focus must not reset mute or volume.

A radio group needs the appropriate keyboard behavior for its context, including one roving Tab stop where applicable, meaningful labels, checked state and disabled choices. Toolbar groups have different arrow/selection rules; do not generalize a product helper without checking that distinction. See the [WAI-ARIA radio-group pattern](https://www.w3.org/WAI/ARIA/apg/patterns/radio/).

## Acceptance cases

The JSON contract identifies the applicable cases and permitted observation methods. All IDs must be present, including honest unknown or justified non-applicability.

| ID | Acceptance and required evidence |
| --- | --- |
| `journey` | Complete the declared process without a mouse, including the useful result and return path. Record the steps and outcome, not only a screenshot of the first page. |
| `keyboard` | Tab/Shift+Tab, activation keys and widget-specific arrows work; there is no unintended trap. Dismissal and back/return restore a useful position. |
| `focus` | Focus is visible and is not entirely hidden by sticky chrome, drawers or notices. Check the active control at narrow widths and after opening/closing transient UI. |
| `semantics` | Controls have correct names, roles, current values and states. Headings/landmarks and language are sensible. Status/error information is perceivable without relying only on color or unnecessarily moving focus. |
| `contrast` | Check actual rendered foreground/background combinations in advertised themes and states: ordinary text at least 4.5:1, large text 3:1, and required non-text visual information 3:1, subject to the standard's exceptions. A token-only calculation is not a page audit. |
| `reflow` | The vertical-content journey works at a measured width of 320 CSS pixels without lost information or unwanted two-dimensional page scrolling. Document any content-specific two-dimensional exception. |
| `browser_zoom` | Use the actual browser menu to reach 200% and repeat the journey. Record browser/version, the zoom setting and observed content/control behavior. Also inspect intermediate zoom levels for clipping. |
| `text_spacing` | With the standard text-spacing overrides, content and controls remain available: line height 1.5, paragraph spacing 2, letter spacing 0.12 and word spacing 0.16 times font size, where applicable to the script. |
| `pointer_targets` | Check target size/spacing and a simple-pointer alternative for any dragging. WCAG 2.2 AA uses 24 by 24 CSS pixels or its documented exceptions; a product may prefer larger controls. |
| `reduced_motion` | Enable the reduced-motion preference and verify the resulting behavior. Remove nonessential transitions/animation without hiding progress or success. This is also an explicit product requirement; animation-from-interactions SC 2.3.3 is AAA, not AA. |
| `error_recovery` | Trigger a safe fixture error/offline condition, understand the message, retry or leave, and recover without losing user input. A truly non-interactive surface may explain N/A with evidence. |
| `voiceover` | A real VoiceOver session completes the declared journey. Record OS/build, browser or terminal/version, VoiceOver version or OS-bundled provenance, language, meaningful announcements and any blocker. |
| `plain_output` | For CLI surfaces, output remains understandable without color or live cursor animation. Preserve text status, actionable errors, paths and existing machine-readable/non-interactive interfaces. |

**Separate simulations from native observations.** A 640-pixel viewport with deviceScaleFactor 2 is a useful layout test, but it is not proof of browser-menu 200% zoom. A 320-pixel viewport is valid evidence for that reflow observation; it does not establish zoom or VoiceOver. A browser accessibility tree, axe result, screenshot or iPhone user-agent string is not an actual assistive-technology or physical-device test.

## Evidence format

Copy [the unknown example](../fixtures/accessibility/receipt.example.json). It is deliberately a fixture with no successful observations.

- `subject` names the repository, surface, kind (`web` or `cli`), intended source SHA/version and exact journey.
- `observed` names what was actually tested: target (`local`, `preview`, `production`, `source_only` or `unknown`), source SHA/version, artifact SHA-256, tested URL and timezone-qualified timestamp.
- `environment` records the actual OS/build, browser or terminal, locale and assistive technology. Leave unavailable facts null and the affected checks unknown/blocked. Executed checks reject explicit missing-data labels such as `unknown`, `unverified` or `not tested` as runtime metadata.
- Each `checks` row has a stable ID, result, method, reason and evidence references with SHA-256 digests. For a passing reflow case include `measurements.viewport_width_css_px`; for browser zoom include `measurements.zoom_percent: 200`.
- Results are `pass`, `fail`, `unknown`, `blocked` or `not_applicable`. Unknown/blocked records use method `none` and explain the missing observation. N/A is allowed only by the contract and needs a reason; an applicable error-recovery exception also needs evidence.
- A `pass` or `fail` records an executed consumer check and therefore needs the observed SHA, artifact digest, time and environment. It cannot be attached only to an unserved source tree.
- Use `record_type: observation` for actual observations. Keep `fixture` for examples and synthetic validator inputs. This label alone does not authenticate an observation.

Release labels may remain null when a surface has no separate release version. Do not invent a version: the required full source SHA and artifact digest identify an executed candidate. Evidence references must identify the recorded observation; explicit missing-data labels, including a label followed by a reason, cannot support a passing or failing check. Relative paths and HTTP(S) references are accepted without being opened or authenticated.

Keep raw private transcripts, user data and credentials out of public artifacts. Use sanitized fixtures and stable evidence references. A reference and digest are necessary record fields, not proof that a file has been independently examined.

The checker reports **declared-case counts**, never a percentage of WCAG coverage. Full WCAG coverage stays `unknown`. It always reports `evidence_verified: false`; an independent reviewer must inspect the actual evidence. A mismatch between intended and observed source revisions remains explicit even if the old deployed version passes its checks.

## Run the checker

From a checkout of this repository:

```sh
python3 scripts/check_accessibility_receipt.py fixtures/accessibility/receipt.example.json
python3 -m unittest discover -s tests -p test_accessibility_receipt.py -v
```

The example is structurally valid but reports `INCOMPLETE`. Normal validation returns 0 for a valid record, including an honest unknown record; it must not be named or reported as a product-accessibility pass.

For an adopted product acceptance gate:

```sh
python3 scripts/check_accessibility_receipt.py path/to/observed-receipt.json --require-complete
```

Exit 0 means all applicable rows claim success with the required record fields, matching revisions, and a non-fixture record: **`READY_FOR_REVIEW`**. Exit 1 means the record is valid but incomplete, failed, mismatched or only a fixture. Exit 2 means invalid/unreadable JSON or contract data. JSON input is limited to 1 MiB; oversized or excessively nested input returns a sanitized error without echoing its contents. Neither mode certifies a product or replaces review.

Consumers may vendor this checker and `contracts/accessibility-v1.json` together at a reviewed, released commit. Preserve their relative layout (`scripts/` or `tools/` alongside `contracts/`) and record both digests. No private repository fetch, hosted service, credentials or package publication is needed.

## Automated and native checks

Reuse each product's existing browser suite. Verify actual collection with its runner's list command and preserve the collected/executed/skipped counts. Then run the relevant scenarios against the exact candidate. A file outside the configured test directory does not add coverage.

An automated axe scan should run after each important state is reached, with the installed engine/rule-set version and selected WCAG tags recorded. A clean scan covers only the rules and states it ran. Do not suppress a rule, exclude the failing control, lower a gate, or change a skipped case into a pass to make a report green.

A native VoiceOver operator should navigate the actual candidate through headings/landmarks, inspect control names and state, activate the primary flow, hear success/error information, and return. Keep that observation separate from keyboard-only automation. Apple's [VoiceOver rotor guidance](https://support.apple.com/guide/voiceover/voiceover-rotor-mchlp2719/mac) describes native navigation. Missing native access is `blocked` or `unknown`, not a reason to manufacture a result.

## Review and delivery

1. The product owner binds the scoped cases to one existing issue/PR and exact candidate.
2. Run automated checks and record actual native observations. Preserve gaps explicitly.
3. An independent reviewer examines the diff and evidence for that same candidate.
4. The existing release/deployment owner publishes only within the already authorized process.
5. Re-check the served artifact identity and the useful journey. Record source and rollout versions separately.

Full WCAG conformance additionally concerns all applicable A/AA criteria, full pages and complete processes; this compact contract is not that assessment. Use the [WCAG 2.2 recommendation](https://www.w3.org/TR/WCAG22/) for the complete scope.

## Primary references

- [Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) and [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).
- [Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html).
- [Text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) and [Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
- [Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html), [Target Size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) and [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).
- [Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).
- [Playwright accessibility testing](https://playwright.dev/docs/accessibility-testing), including the limits of automated checks.
