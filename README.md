# Unity Asset Doctor

Catch asset repository problems before opening Unity. A read-only command-line tool maintained by [nullbinllc-bot](https://github.com/nullbinllc-bot).

Unity assets depend on `.meta` files to preserve identity. Losing one during a merge or copying assets with duplicate GUIDs can break scenes, prefabs and materials. This tool checks those relationships on a machine without Unity, a license, or graphics hardware.

## Downloads

Download the Windows ZIP or Linux tarball from [GitHub Releases](https://github.com/nullbinllc-bot/unity-asset-doctor/releases/latest). Extract the entire archive, then open `START-HERE.txt`. Both packages require Python 3.10 or newer; they do not bundle Python. A Python wheel is also available for environments that install Python packages.

Each release includes `SHA256SUMS.txt` to check artifact integrity. These are checksums, not signed attestations.

## Local dashboard

Linux and Windows are supported with **Python 3.10 or newer**. Download or clone the repository; there are no runtime packages to install. Run commands from the extracted repository directory.

**Linux:**

```sh
bash launch.sh
bash launch.sh "/home/you/Unity Projects/MyGame"
```

**Windows:** double-click `launch.cmd` for the demo, or drag a Unity project folder onto it to launch the dashboard for that project. From Command Prompt:

```bat
launch.cmd
launch.cmd "C:\Unity Projects\MyGame"
```

If Python is not found on Windows, install Python 3.10 or newer with its PATH option enabled, reopen the terminal, then retry. The launcher tries `py -3`, then `python`. On Linux it tries `python3`, then `python`. Both launchers print the local browser address and reject unsupported Python versions. Press Ctrl+C in the launcher terminal to stop.

Try it with sample assets first. This creates a temporary synthetic project and removes only that temporary project when the server stops:

```sh
python -m unity_asset_doctor --demo
```

Then scan your own Unity project:

```sh
python -m unity_asset_doctor /path/to/UnityProject --ui
```

Open **http://127.0.0.1:8765** in your browser. The NullBin dashboard includes:

- Scan summary, duration, errors and warnings.
- Search by path, check or message; filter by severity, check and review status.
- Sorted, paginated results and a detail panel with suggested next steps.
- Mark findings reviewed and copy asset paths without modifying files.
- JSON and Markdown downloads.
- Baseline loading and configurable exclusions and texture thresholds.
- The last five scans for comparison during the browser session.
- New/resolved finding counts and a "New since last scan" filter.
- Reset all filters with one button.
- Keyboard access, a search shortcut (`/`) and a responsive layout.

The UI server binds to localhost and only scans the project selected at launch. It does not serve your asset files. Scan and review history live in browser memory and reset on reload. Scan configuration comes from the dashboard controls; CLI report options apply to command-line scans. Stop the server with Ctrl+C. Use `--port 8876` to choose another port.

For a project on a remote server, forward the local port over SSH from your computer:

```sh
ssh -L 8765:127.0.0.1:8765 ubuntu@YOUR_SERVER
```

Then open the same localhost address on your computer. Keep the dashboard bound to localhost.

Try a synthetic project with deliberate findings:

```sh
python examples/create_demo.py /tmp/asset-doctor-demo
python -m unity_asset_doctor /tmp/asset-doctor-demo --ui
```

Choose a new directory; the demo generator refuses to overwrite existing files.

![NullBin dashboard showing findings in the synthetic demo project](docs/dashboard.png)

## Run

Requires Python 3.10 or newer. No runtime dependencies, account, network access, or Unity installation needed. From this repository:

```sh
python -m unity_asset_doctor /path/to/UnityProject
python -m unity_asset_doctor /path/to/UnityProject --format json
python -m unity_asset_doctor /path/to/UnityProject --max-texture-size 4096 --fail-on warning
```

On systems where Python is named `python3`, use that instead. An installable command is declared in `pyproject.toml`; the module commands above run directly from a checkout.

The project must contain an `Assets` directory. Assets and checked-in Packages are scanned; Library, builds, ProjectSettings and hidden files are not traversed. Symlinks are skipped. The scanner changes no project files.

## Checks

| Rule | Severity | Meaning |
| --- | --- | --- |
| `missing-meta` | Error | File or folder has no sidecar metadata |
| `orphan-meta` | Error | Metadata has no corresponding asset |
| `invalid-meta` | Error | Missing, malformed, multiple or reserved top-level GUID |
| `duplicate-guid` | Error | Multiple metadata files declare the same GUID |
| `unresolved-guid` | Warning | Serialized YAML reference has no owner in scanned roots |
| `large-texture` | Warning | PNG/JPEG source dimension exceeds the threshold, default 2048 px |
| `invalid-png-header` | Warning | PNG dimensions cannot be read from the header |
| `unreadable-jpeg-header` | Warning | JPEG dimensions are unavailable within the 1 MiB parsing limit |
| `lfs-pointer` | Error | A Git LFS pointer is present instead of a downloaded asset |
| `unscanned-yaml` | Warning | Serialized file exceeds the 32 MiB parsing limit |
| `merge-conflict` | Error | Unresolved conflict marker in a serialized asset or metadata |

Exit code `0` means no findings at the selected failure level; `1` means findings met that level; `2` means invalid input or a scan failure. `--fail-on error` is the default; `warning` includes both levels; `never` produces reports without failing on findings. Scan failures still return `2`.

JSON has `schema_version`, `files`, and `findings`. Each finding includes `path`, `line` (one-based), `rule`, `severity`, and `message`. Results are sorted for reproducible comparisons.

## Package references

Registry packages may be absent from a clean checkout. An unresolved GUID is therefore a warning, not proof of a broken reference. Point to specific resolved package directories as needed:

```sh
python -m unity_asset_doctor /path/to/project --reference-root /path/to/package-assets
```

Repeat `--reference-root` for additional directories. Extra roots are also audited and their findings use absolute paths. The tool does not download packages or resolve the package manifest.

Importer references inside `.meta` files are checked as well as references in serialized YAML assets. The metadata file's own top-level GUID declaration is excluded from reference checks.

## Adopt in an existing project

Start by saving a JSON baseline outside Assets, then fail CI only on new findings:

```sh
python -m unity_asset_doctor /path/to/project --format json --fail-on never > baseline.json
python -m unity_asset_doctor /path/to/project --baseline baseline.json --fail-on warning
```

A baseline suppresses exact matches of path, line, rule, severity and message. It does not fix findings. Line movement or a changed diagnostic brings a finding back for review. Keep the baseline in version control and review changes; CI should consume it, not regenerate it automatically. Scan errors still fail even with a baseline. Counts in filtered reports describe the remaining findings.

Exclude a known vendor subtree or matching asset paths:

```sh
python -m unity_asset_doctor /path/to/project --exclude Assets/Vendor --exclude 'Assets/Generated/*'
```

Exclusions are case-sensitive and use forward slashes. A literal prefix skips the path and its descendants; glob patterns use Python `fnmatch` semantics (`*` can match slashes). Excluded metadata cannot resolve references, so exclusions may create unresolved-reference warnings. Patterns for roots outside the project match their absolute paths.

Generate a portable Markdown report for review or a CI job summary:

```sh
python -m unity_asset_doctor /path/to/project --format markdown --fail-on never > report.md
```

Paths and messages are escaped in Markdown tables. Reports can contain internal asset names; review before posting publicly.

## Review changes between scans

The dashboard compares each completed scan with the preceding scan in this browser session. Select **New since last scan** to focus on added findings. A finding matches by path, line, check, severity and message; moving lines can therefore count as a change. The comparison also counts resolved findings. Changing scan settings or exclusions can change those counts, so compare results with the same scope when evaluating a fix.

Git LFS pointers are reported as errors because they contain an object's identity instead of the usable asset contents. The tool recognizes v1 pointers with a SHA-256 object ID and size; it does not download objects. Review your repository's LFS configuration and use your normal LFS checkout workflow before rescanning. See the [Git LFS pointer specification](https://github.com/git-lfs/git-lfs/blob/main/docs/spec.md).

## Add to a Unity repository's CI

Place the tool checkout outside your Unity project's Assets folder. For example, after checking out your Unity project in GitHub Actions:

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: '3.12'
- uses: actions/checkout@v4
  with:
    repository: nullbinllc-bot/unity-asset-doctor
    path: .tools/unity-asset-doctor
- run: python .tools/unity-asset-doctor/run.py . --format json
```

The example requires this repository to be published at that address. Pin the tool checkout to a reviewed commit when adopting it.

## Limits and validation

This is a static repository audit, not a Unity build validator. It does not validate fileIDs, missing components, binary serialized assets, dynamically loaded assets, or AssetDatabase behavior. Reference scanning examines metadata and files beginning with `%YAML` (including a UTF-8 byte order mark). Source PNG dimensions come from IHDR headers and JPEG dimensions from SOF headers within the first 1 MiB. These checks do not decode images, measure GPU memory or validate full image contents. Unusual JPEGs with deferred height or very large metadata may produce an unreadable-header warning. Conflict checks cover serialized YAML and metadata, not scripts or arbitrary text. Texture import settings may downsize source images. Hidden assets and symlinks are excluded. Text parsing is capped at 32 MiB per file; a scan holds one decoded text asset at a time.

Automated synthetic regression tests cover metadata integrity, importer and asset references, PNG/JPEG dimensions, LFS pointers, merge conflicts, baseline filtering, exclusions, report escaping, exit codes, demo startup, platform launchers, the local HTTP API and preservation of input bytes. Browser integration tests cover the dashboard's main flows, scan comparisons and narrow-screen layout. Linux/Python 3.12 tests run locally; CI runs the suite on Linux and Windows with Python 3.10, 3.12 and 3.13. Windows launcher and API execution remain **NOT VERIFIED** until that revision's Windows CI job completes. Unity Editor and headset integration are **NOT VERIFIED**.

## Development and ownership

```sh
python -m unittest discover -s tests -v
```

Maintainer: **nullbinllc-bot**. Licensed under MIT. See [CONTRIBUTING.md](CONTRIBUTING.md) for useful ways to help.
