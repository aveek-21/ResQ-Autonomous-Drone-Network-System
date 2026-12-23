# Security and Operator Approval

Create the initial administrator with
`python -m resq.api.bootstrap_operator --operator-id OP001`. The command
prompts for a password of at least 12 characters and stores only its Argon2
hash in the local SQLite operator database. Password bootstrap is not exposed
through an unauthenticated API endpoint.

Access tokens are bearer-style opaque development tokens. The initial
implementation stores them in memory, so operators must sign in again after
the API restarts. Audit records and other operational state also remain in
memory.

Hardware mode is explicitly separate and does not expose physical flight
commands until a validated hardware adapter is implemented.

In simulation mode, ground-control operations are available without signing
in. Unauthenticated changes are audited as anonymous. In hardware mode,
operator authentication is still required; physical flight commands are not
implemented until a validated hardware adapter is available.
