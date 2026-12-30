# Desktop builds and signing

Tracking and remaining acceptance: [#1081](https://github.com/superche/openmatlab/issues/1081).
Design: [ISSUE-1081](design/ISSUE-1081-desktop-distributions.md).

## Get test builds

Open Actions → Desktop distributions → a successful run → Artifacts.
`unsigned-windows-x64` contains a per-user `.exe` installer;
`unsigned-macos-arm64` contains a `.dmg`. Both include checksums.
These builds require no installed Python. They are development builds without
public-trust signing; macOS PyInstaller's ad-hoc signature is not Developer ID.
For terminal use, `openmatlab-cli.exe` is beside the Windows launcher; on macOS
use `OpenMATLAB.app/Contents/MacOS/openmatlab-cli`.

Local native build (Python 3.12, matching target architecture):

```sh
python -m pip install -e '.[numpy,plot]' PyYAML -r packaging/requirements.txt
python -m PyInstaller --noconfirm --clean packaging/openmatlab.spec
# macOS
python packaging/smoke.py dist/OpenMATLAB.app/Contents/MacOS --arch arm64
# Windows
python packaging/smoke.py dist/OpenMATLAB --arch x64
```

## Apple personal developer account

Paid Apple Developer Program membership is needed for Developer ID signing and
notarization, not for building or local testing. Personal membership suffices;
App Store distribution and an enterprise account are unnecessary.

1. Sign into [Apple Certificates](https://developer.apple.com/account/resources/certificates/list).
   Create **Developer ID Application**, not Apple Development or Apple Distribution.
   Generate the CSR with Keychain Access on your Mac if requested.
2. Install the downloaded certificate in Keychain Access. Under **My Certificates**,
   expand it and confirm its private key exists. Export certificate plus private key
   as `.p12`, protected by a strong export password. Keep this file outside the repo.
3. In [GitHub environments](https://github.com/superche/openmatlab/settings/environments),
   create `release`; restrict deployments to main and protected `v*` tags.
   Add these environment secrets (never send values in chat):

   | Secret | Value |
   | --- | --- |
   | `APPLE_CERTIFICATE_BASE64` | `base64 -i /absolute/path/DeveloperID.p12` output |
   | `APPLE_CERTIFICATE_PASSWORD` | The p12 export password |
   | `APPLE_ID` | Apple account email |
   | `APPLE_APP_PASSWORD` | App-specific password from account.apple.com, not login password |

4. Add environment variables:

   | Variable | Value |
   | --- | --- |
   | `APPLE_TEAM_ID` | Team ID from Apple membership details |
   | `APPLE_SIGNING_IDENTITY` | Exact `Developer ID Application: Your Name (TEAMID)` identity |

   Find the identity locally with `security find-identity -v -p codesigning`.
   For this DMG route no Developer ID Installer certificate is needed.
5. Once the workflow is merged, run Desktop distributions on **main**, enable
   `sign_macos`. Download `signed-macos-arm64`. Windows remains an unsigned build
   in that run. The workflow signs nested binaries/app, notarizes and staples the
   app, creates and signs the DMG, then notarizes/staples the DMG.
6. Download using a browser onto a clean Apple Silicon Mac, install by dragging to
   Applications, open normally, calculate a matrix and draw a figure. Record the
   result in #1081. Automated `codesign`, `stapler`, and `spctl` checks are additional
   evidence, not a substitute for this downloaded-app check.

[Apple Developer ID](https://developer.apple.com/developer-id/) ·
[GitHub certificate handling](https://docs.github.com/en/actions/how-tos/deploy/deploy-to-third-party-platforms/sign-xcode-applications)

## M24 artifact preflight (not release acceptance)

The maintainer confirmed on 2026-12-30 that the original joint-publication
acceptance remains in force. Unsigned Windows and macOS development installers
are useful for testing, not substitutes for the tagged signed release
artifacts. SignPath enrollment was declined; do not suppress SmartScreen or
other system security warnings. Apple signing identity and end-to-end notarization
remain unverified; environment variable/secret names alone do not establish
valid signing material.

Check a downloaded artifact in a separate directory containing only the
installer and its `.sha256` file. Supply the expected version and kind from
the source/build record, not inferred from the filename:

```sh
python packaging/verify_desktop_artifact.py PATH_TO_WINDOWS_ARTIFACT --version 0.0.2 --platform windows-x64 --kind development
python packaging/verify_desktop_artifact.py PATH_TO_MACOS_ARTIFACT --version 0.0.2 --platform macos-arm64 --kind release
```

Use `--kind development` for either unsigned artifact and `--kind release`
for either release-labeled artifact. The verifier checks the version, expected
label, file pair and bytes; it does not establish signatures, notarization,
native installation, exact-tag gates, or permission to publish. Both
unsigned labels are rejected when verifying release artifacts. Verify native
build/smoke logs and perform downloaded-app tests on clean machines.

## Joint release policy and current blockers

The existing `desktop.yml` and its release-policy test remain unchanged.
A version tag must match both version declarations and identify a main
ancestor. Publication requires the unit/BDD and full corpus gates at the
tagged SHA, both native builds, both verified signing paths, and both
installers with checksums in one Release. Do not publish either platform
independently or overwrite existing assets. No public tag while nightly
regressions remain; #1081 tracks the pending signing and clean-machine
acceptance. Do not tag or publish from the current state or silently
substitute self-signing.

Developer-oriented CLI commands (`test`, `defects`, subprocess corpus `run`) are
not part of standalone acceptance; they rely on a development checkout/tools.
Broader frozen CLI support remains tracked by #1081.
