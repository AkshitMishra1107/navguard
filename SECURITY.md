# Security

Do not post credentials, private captures, account identifiers or sensitive logs in public issues. Report vulnerabilities through GitHub's private security advisory feature when enabled; otherwise contact the maintainer before disclosing details.

Supported scope is the current release. Install constrained dependencies, keep Dependabot updates reviewed, and run the security workflow. Production uses OIDC; never put AWS access keys or Gemini keys into workflows or the public site.

The local HTTP server binds to loopback. The assistant uses a separate read-only SQL boundary with fixed approved intents, rejects external functions and write operations, and records audit outcomes. Public builds use reviewed documentation and replace owned generated output so stale private assets cannot survive a rebuild.

Source URLs are HTTPS. Capture has bounded retries and size limits. Immutable raw hashes detect mutation. Missing reference evidence stays skipped. AWS buckets block public access, live capture is disabled by default, and Athena has a scan limit. Read `DATA_NOTICE.md` before any live archive or publication.
