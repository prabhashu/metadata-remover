# Contributing

Thanks for helping make photo sharing safer.

## Reporting a leak or a bug

Open an issue describing the file format and the metadata that survived
cleaning. **Please do not attach private originals** — a small synthetic
file that reproduces the problem, or the output of
`metadata-remover --check --json yourfile`, is enough.

## Development

No third-party dependencies; Python 3.9 or newer is all you need.

```bash
git clone https://github.com/prabhashu/metadata-remover.git
cd metadata-remover
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Pull requests

- Add or update tests for any format handling you change. Synthetic test
  files built in code are preferred over binary fixtures.
- Keep the "no re-encoding, no network, no dependencies" rule: cleaning must
  only drop metadata blocks and copy image data through unchanged.
- Never print metadata *values* (GPS coordinates, names) in logs or errors;
  report only the kinds of metadata found.
- Update `CHANGELOG.md` under "Unreleased".
