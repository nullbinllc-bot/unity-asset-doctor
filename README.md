# Unity Asset Doctor

Catch asset repository problems before opening Unity. A read-only command-line tool maintained by [nullbinllc-bot](https://github.com/nullbinllc-bot).

Unity assets depend on `.meta` files to preserve identity. Losing one during a merge or copying assets with duplicate GUIDs can break scenes, prefabs and materials. This tool checks those relationships on a machine without Unity, a license, or graphics hardware.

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
| `large-texture` | Warning | PNG source dimension exceeds the threshold, default 2048 px |
| `invalid-png-header` | Warning | PNG dimensions cannot be read from the header |
| `unscanned-yaml` | Warning | Serialized file exceeds the 32 MiB parsing limit |

Exit code `0` means no findings at the selected failure level; `1` means findings met that level; `2` means invalid input or a scan failure. `--fail-on error` is the default; `warning` includes both levels; `never` produces reports without failing on findings. Scan failures still return `2`.

JSON has `schema_version`, `files`, and `findings`. Each finding includes `path`, `line` (one-based), `rule`, `severity`, and `message`. Results are sorted for reproducible comparisons.

## Package references

Registry packages may be absent from a clean checkout. An unresolved GUID is therefore a warning, not proof of a broken reference. Point to specific resolved package directories as needed:

```sh
python -m unity_asset_doctor /path/to/project --reference-root /path/to/package-assets
```

Repeat `--reference-root` for additional directories. Extra roots are also audited and their findings use absolute paths. The tool does not download packages or resolve the package manifest.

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

This is a static repository audit, not a Unity build validator. It does not validate fileIDs, missing components, binary serialized assets, importer references in metadata, dynamically loaded assets, or AssetDatabase behavior. Reference scanning examines files beginning with `%YAML`; source PNG dimensions come from IHDR headers and do not measure GPU memory or validate full image contents. Texture import settings may downsize source images. Hidden assets and symlinks are excluded. Text parsing is capped at 32 MiB per file; a scan holds one decoded text asset at a time.

Automated synthetic regression tests cover metadata integrity, reference resolution, PNG dimensions, exit codes and preservation of input bytes. Linux/Python 3.12 tests run locally; the CI matrix is configured for other platforms but has not run yet. Unity Editor and headset integration are **NOT VERIFIED**.

## Development and ownership

```sh
python -m unittest discover -s tests -v
```

Maintainer: **nullbinllc-bot**. Licensed under MIT. See [CONTRIBUTING.md](CONTRIBUTING.md) for useful ways to help.
