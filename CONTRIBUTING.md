# Contributing to shared CI

A change here can affect several repositories through a short caller workflow. Start by identifying the reusable workflow or evidence validator and which documented input or result changes. Check existing pull requests before working on the same behavior.

## Verify a change

The [self-check workflow](.github/workflows/self-check.yml) defines the current checks. Its local evidence-validator command is:

```sh
python3 -m unittest discover -s tests -p 'test_*receipt.py' -v
```

CI also runs actionlint, its pinned workflow analysis and the reusable checks against committed fixtures. Record which checks actually ran; a validator accepting a receipt proves its structure and consistency, not that an external product test happened.

For a workflow change, preserve documented inputs, minimal permissions, pinned third-party actions and checkout without persisted credentials. Pass untrusted values through the existing validated input paths. Use synthetic fixture data and disposable callers, not production secrets or a live deployment.

For a documentation-only change, check every referenced file and command against the current workflow. Explain any consumer migration separately instead of silently changing the caller contract.

## Submit the result

Describe the affected callers, expected behavior, checks and remaining limits. Keep the diff focused, preserve [LICENSE](LICENSE), and state the source of any third-party material. No consumer repository or deployment is changed automatically by a pull request here.

Keep feedback respectful and based on evidence. Report sensitive details through [SECURITY.md](SECURITY.md), not public logs.
