# Enable the remaining external checks

The project's source and offline checks are available. PyPI and AWS became
reachable after the network update. The old default credentials returned
`InvalidClientTokenId`; the new `navguard` browser-login profile passed STS and
was used to deploy the private stack. Automatic approval review stopped
dependency installation and graphical credential entry after detecting an
unidentified Visual Studio telemetry request, including with telemetry opt-outs.
These rejected commands must not be retried unchanged. The terminal credential
store uses native Windows encryption, with no graphical framework or network I/O.

## Command network access

In ChatGPT, open **Settings → Data controls → Work network access** and, when
available, enable **Allow public internet access**. This allows shell/code
commands to download dependencies and contact the project services. The
desktop app may also expose a permissions control beneath the composer.
An administrator restriction can still prevent access. Changes may require
the execution environment to refresh after the current command finishes.

Keep the filesystem restricted to this project where the controls permit it.
The required services are PyPI/package downloads, AWS APIs in ap-south-1 and
the Gemini API. GitHub access is needed later when publishing or running CI.
Do not disable your Windows firewall or certificate verification.

Official reference: https://learn.chatgpt.com/docs/sandboxing

## Gemini key

Open https://aistudio.google.com/apikey yourself, sign in, and create or select
an API key. Creating a new account or accepting terms remains your action.
Never paste the key into the chat.

From ordinary PowerShell in this project folder, run:

```powershell
.\scripts\setup-gemini.ps1
```

The script accepts a hidden key and saves it encrypted with Windows DPAPI for
the current Windows user in `data/private/gemini-key.dpapi`. Entry makes no
network requests and does not load a graphical form. This directory is ignored
by Git and excluded from checkpoints. No plaintext credential file is written.
The assistant decrypts the key locally only when using Gemini. Pass an optional
`-Model YOUR_AVAILABLE_MODEL`, or let it discover a stable Flash model separately.
A failed API test never removes the saved key.

Gemini REST requests use at most three attempts with exponential backoff and
jitter for transient HTTP/network errors. Authentication errors are not retried.
Redirects are rejected so the credential header is not forwarded to another
location. The earlier 503 is a service response, not proof of an invalid key.

Reference: https://ai.google.dev/gemini-api/docs/api-key

Retry guidance: https://aistudio.google.com/docs/troubleshooting#retry-strategy

## AWS local login

The installed AWS CLI is version 2.36.38 and supports browser login. For a
personal AWS account, run in your own PowerShell terminal:

```powershell
aws login --profile navguard --region ap-south-1
aws sts get-caller-identity --profile navguard
```

Complete the browser sign-in and authorization yourself. This named profile
keeps the existing invalid default-profile keys from overriding the new login.
Do not paste passwords, access keys, session tokens or authorization codes into
chat. IAM identities need `SignInLocalDevelopmentAccess` or equivalent access
for this login flow. IAM Identity Center and AWS Academy lab credentials have
their own authentication flows; do not replace a restricted lab role with a
personal account merely to obtain more permissions.

When running project commands manually, set `$env:AWS_PROFILE = 'navguard'` in
that terminal. The completion script also accepts `-AwsProfile navguard`.
No login writes or credential changes are performed by the project itself.

This session has read-only access to the AWS cache. If an AWS CLI call reports
permission denied for `.aws/login/cache`, run the STS check in your own terminal
to let the CLI refresh its cached credentials, then resume project checks.
Do not move cached tokens into the repository or share them in chat.

Reference: https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html

## One-command verification

```powershell
.\scripts\complete.ps1
```

This creates an isolated release environment, installs dependencies and runs
the actual DuckDB/dbt, lint, SAM template, export/rebuild, assistant and report
checks. Add `-Gemini` to evaluate the configured model and `-Deploy` to deploy
the reviewed stack with live capture disabled, then verify Athena on synthetic
inputs. The JSON release report keeps blocked and pending gates explicit.

GitHub publication stays deferred. Native browser/Power BI reviews and genuine
live operating history remain separate evidence requirements.
