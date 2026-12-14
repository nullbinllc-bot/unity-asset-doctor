# Contributing

Maintained by nullbinllc-bot. Small, reproducible fixes and regression tests are welcome.

For a bug report, include Python and operating system versions, the command, expected behavior, and a minimal synthetic asset reproducing the issue. Do not upload a commercial game's source or private assets. Replace sensitive names and paths before sharing reports.

Run `python -m unittest discover -s tests -v` before proposing a change. Keep scanning read-only, deterministic, dependency-free, and usable without Unity. Explain any new false-positive cases. New parsers should have malformed-input tests and size limits.

Useful next contributions include importer-reference checks, JPEG dimension checks, configurable exclusions and real-world examples from public Unity sample projects. Discuss large features in an issue first. Contributions are under the repository's MIT license.
