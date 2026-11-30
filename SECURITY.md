# Security policy

## What to report privately

Report these privately, never in a public Issue or pull request:

- a bug in a verifier, a judge or a Lean statement that lets a wrong result be accepted (a forged record);
- a way for submitted code to read a secret, write to `main` or `records`, or change a trusted input;
- a way to get a result credited without the review the contracts require.

A verifier bug that only rejects a correct result can go in a public Issue with the verifier bug template.

## The private channel

The private channel is **GitHub private vulnerability reporting**. Use "Report a vulnerability" on the
repository's Security tab: https://github.com/hculap/Open-Physics-Problems/security/advisories/new

A maintainer enables private vulnerability reporting at lock-down, when the repository becomes public.
GitHub does not offer it while a personal repository is private, and until then only the maintainers can
see the repository. If the button is missing after lock-down, open an Issue that says only that you have
a private report, without any details, and a maintainer will reply with a private channel.

## What happens next

- A maintainer confirms the report and keeps it private until a fix is merged.
- A fix bumps the family's `version`, so its specification id changes. The affected results are
  re-verified, and those that no longer pass are revoked through a decision file.
- The reporter is credited in the "reported bugs" count through a `bug-credit` decision, unless they ask
  not to be named.
- A solution that exploits the bug is not accepted.
