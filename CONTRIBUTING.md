# Contributing
## Set up and run tests
From the repository root, install hwpkit with the extras and pytest, then run the tests:
```sh
pip install -e '.[full]' pytest
pytest
```
GitHub Actions runs tests on Python 3.9 to 3.15 on every push to the main branch and on every pull request. The 8 tests that need a real `.hwp` or `.hwpx` file run locally, not in CI.
## Issues and pull requests
Use only synthetic documents as test files. If a document fails, attach a synthetic file that shows the failure. Never commit a real document or attach a file with personal data. See `docs/GOTCHAS.md` for the failure modes.
Open one pull request per change. Run `pytest` before opening it.
## Security reports
Follow the repository's security policy and use GitHub private vulnerability reporting. Report a crash, a hang, unbounded memory use or a write outside the output path there, not in a public issue.
