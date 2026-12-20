# Access and recovery

## Local isolation

Keep the demo on loopback with fictional data. The seven initial credentials are separate, randomly generated local files with mode 0600. They are never served by a web route. The old shared credential is obsolete. Its private file can remain with a pre-upgrade backup. Keep all .local-* files out of Git, together with the database, mail, media, exports and printed documents.

Admin → Accounts can create inactive accounts, manage existing roles and set a new temporary password. A student login can be linked to an unclaimed pupil when assigning the student role. Parent links use the primary guardian or an additional Guardian link. Protect the administrator account. It can grant privileged roles. Family roles are restricted to a single role through this form. Changes increment the account epoch and invalidate existing sessions. The operator cannot modify their own access here.

Sessions expire after one hour of inactivity and are set to expire at browser close. An account with a temporary password must change it before accessing the portal. Sensitive credentials are not written to audit event data. Throttling uses a process-local IP cache. Auth events record login, failure, logout and recovery actions. Application and Django administrative actions have separate logs.

## Recovery exercises

1. Use Change password while signed in. The original credential file is not refreshed after a password change.
2. For a forgotten password use Forgot password and the matching fictional email, e.g. parent@example.invalid. With local settings the message is written under .local-mail in the project. Open the newest matching private message locally. The one-time link expires in 30 minutes. No external provider is contacted. Keep the link private.
3. A verified administrator can issue another temporary credential to other accounts. For the demo administrator, a trusted operator with local console access can run `sh mm recover admin`. This prompts twice without echoing the credential, reactivates the account, clears OTP, revokes sessions, audits recovery and forces a password change. Run only if recovery is necessary.
4. Staff can opt into TOTP through Authenticator. Scan the private QR locally and confirm using the current password and a fresh code. Subsequent logins require the code. Disabling also requires the password and a fresh code. If an enrolled non-admin loses the device, password reset alone does not clear OTP. There is no general lost-device support desk workflow.

## Boundaries and review

The founder reads financial reports and decides adjustments independently of the maker. The accountant posts and closes cash days. The admin maintains configuration and data. The principal verifies, rejects, approves and publishes exams. Assigned teachers see their classes and subjects. Family queries, exports and forms are scoped to the authorized pupil. Private receipts and history downloads require login. Public application fields exclude internal review and response fields.

Only published page photos are served. Uploads are restricted to JPEG or PNG stills up to 2 MiB and six megapixels, then converted to bounded JPEG derivatives. Enquiry responses use a reserved example domain and only the local demo mail backend. No arbitrary uploads are served from a public media directory.

Before introducing real records, require protected secrets and OTP storage, a shared throttle, credential delivery and lost-device procedures, independent permission testing, retention and privacy review, encrypted backups and service accounts. Current TOTP seeds are stored in the private database. Restrict filesystem and database access accordingly. Local administrators with unrestricted database ownership can change schema and safeguards.
