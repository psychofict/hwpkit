# Security policy

hwpkit parses HWP and HWPX files, which often come from outside your
organisation. A file that crashes the parser, makes it hang or use
unbounded memory, or makes it write outside the output path is a security
issue, and we want to hear about it.

## Supported versions

Fixes go into the latest 1.x release on PyPI. Upgrade with
`pip install -U hwpkit`.

## Reporting a vulnerability

Please report it privately, not in a public issue:

- through GitHub's **Report a vulnerability** button on the repository's
  Security tab, or
- by email to contact@ebenworks.co with "hwpkit security" in the subject.

Include the hwpkit and Python versions, what happens, and if you can, a
file that triggers it. If the file holds personal data, say so and we
will arrange a private way to send it.

We confirm every report we receive, and credit you in the changelog when
the fix is released unless you prefer otherwise.
