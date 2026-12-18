# Security policy

## Reporting a vulnerability

Use GitHub's private vulnerability reporting for this repository. Do not include patient data, credentials, or exploit details in a public issue.

## Dependency alerts

Dependency update pull requests are generated weekly. The security workflow runs the test suite and `pip-audit`; investigate every new advisory, update to a patched release, and verify the application's behavior before merging.

## Credentials and patient data

Keep `.env` local and use deployment secrets for hosted environments. If a credential was committed, revoke or rotate it immediately; deleting it from the latest revision does not remove it from Git history. Do not use this demo with real patient information until authentication, authorization, privacy, retention, audit, and regulatory requirements have been implemented and independently reviewed.
