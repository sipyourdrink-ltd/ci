# Reporting a sensitive workflow issue

Do not put tokens, repository secrets, private workflow logs or private repository names into a public report. Use a synthetic caller and explain the affected workflow or validator without exposing credentials.

If this repository's [Security tab](https://github.com/sipyourdrink-ltd/ci/security) offers **Report a vulnerability**, use that private channel. Otherwise, ask the [studio](mailto:hey@sipyourdrink.ltd) for a private channel with the subject “Shared CI private report”. Keep that first message free of sensitive details.

Include the exact workflow revision, caller configuration with sensitive values removed, expected behavior and what you actually observed. Do not test against another repository or production account as part of a report.

No response time or bounty is promised. This file provides a reporting route, not permission to probe third-party systems or change repository settings.
