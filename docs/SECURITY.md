# Local trust boundary
Loopback only. Django password hashes, database sessions, CSRF, template escaping, restricted hosts and per-process login/application throttles are enabled. Demo credentials are shared. Generated secrets are ignored by Git. Protect local machine access. Audit covers portal writes and Django admin changes through separate logs. CLI and direct database operations bypass portal controls.

Before deployment require unique credentials, HTTPS, secure cookies, shared rate limits, restricted staff and guardian selectors, immutable ledger enforcement, independent authorization review, encrypted backups, tested restore and retention policies. No external payments, AI transfers or real data.
