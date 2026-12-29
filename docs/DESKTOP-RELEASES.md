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

## M24 release candidates (not a published release)

The [M24 decision](https://github.com/superche/openmatlab/milestone/25) accepts a
clearly **unsigned Windows x64 installer** as an interim distribution. The
SignPath application was declined; do not suppress SmartScreen or other system
security warnings. Signed and notarized macOS arm64 is a separate track. Its
signing identity type and end-to-end notarization are not yet verified. The
maintainer configured Apple material names in the `release` environment; this is
not proof that the material is valid, and no secret value is needed for preflight.

Check a downloaded candidate in a separate directory containing only the
installer and its `.sha256` file. Use the expected version from the source/release
record, not a version inferred from the filename:

```sh
python packaging/verify_desktop_artifact.py PATH_TO_WINDOWS_ARTIFACT --version 0.0.2 --platform windows-x64
python packaging/verify_desktop_artifact.py PATH_TO_MACOS_ARTIFACT --version 0.0.2 --platform macos-arm64
```

The verifier checks the exact version, track label, file pair and bytes; it does
not establish signature validity, notarization, OS security warnings, installation,
or that the tagged quality gates passed. An unsigned development macOS DMG is
intentionally rejected on the macOS release track. Check native build/smoke logs
and perform the clean-machine test independently. Be explicit about which track
is available and which is still pending.

## Release policy and current blocker

Both tracks must retain the unit/BDD gate and full corpus regression gate at the
exact tagged main revision. The accepted policy allows a successfully verified
platform to release independently of the other platform. Never overwrite prior
release assets; each published installer must include its checksum and build
provenance. No public version tag while the nightly regression gate is failing.

**Current state:** `desktop.yml` still reflects the original dual-signed policy:
its tagged Windows build requires SignPath and `publish` requires both matrix
builds and downloads only signed artifacts. Its existing workflow test explicitly
asserts that original joint publication rule. The workflow and existing test are
unchanged in this preflight cut; the mismatch is tracked by #1081 and must be
resolved before using the interim unsigned Windows path. Do not tag or publish
from the current state. Future Windows public-trust signing can be revisited when
a signing provider is approved; do not silently substitute self-signing.

Developer-oriented CLI commands (`test`, `defects`, subprocess corpus `run`) are
not part of standalone acceptance; they rely on a development checkout/tools.
Broader frozen CLI support remains tracked by #1081.
