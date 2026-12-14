# Contributing

Maintained by nullbinllc-bot. Small, reproducible fixes and regression tests are welcome.

For a bug report, include Python and operating system versions, the command, expected behavior, and a minimal synthetic asset reproducing the issue. Do not upload a commercial game's source or private assets. Replace sensitive names and paths before sharing reports.

Run `python -m unittest discover -s tests -v` before proposing a change. Keep scanning read-only, deterministic, dependency-free, and usable without Unity. Explain any new false-positive cases. New parsers should have malformed-input tests and size limits.

For dashboard changes, run `tests/browser_smoke.cjs` with Node and Playwright available in your development environment. Start the dashboard on a generated demo project first, then run:

```sh
node tests/browser_smoke.cjs http://127.0.0.1:8765
```

The browser script covers scanning, filtering, reviewing, downloads, baselines, settings, history and narrow-screen overflow. It writes review screenshots under `/tmp`. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` if using an existing Chrome/Chromium binary instead of Playwright's browser. This browser tooling is optional for users and is not a runtime dependency.

Dashboard code must render asset names as text, preserve keyboard access, and never expose arbitrary project files. Keep the API bound to loopback and verify its origin and request checks when changing routes.

Useful next contributions include SARIF output, texture importer setting analysis and real-world examples from public Unity sample projects. Discuss large features in an issue first. Contributions are under the repository's MIT license.
