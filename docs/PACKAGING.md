# Android APK Packaging & Releases

Guide for building, signing, and publishing the OpenTick Android APK to GitHub Releases.

## Two build modes: Bundled (default) vs. Hosted (`CAP_SERVER_URL`)

[web/capacitor.config.ts](../web/capacitor.config.ts) supports both modes with no hardcoded server URL in the repo:

- **Default / F-Droid / Self-hosters (bundled):** Omit `CAP_SERVER_URL`. Capacitor bundles `web/dist/` inside the APK and the login screen asks for a **Server URL**.
- **Personal auto-updating (hosted):** Set `CAP_SERVER_URL` when running `cap sync`:
  ```bash
  CAP_SERVER_URL=https://opentick.jarv.dev npm run cap:sync
  ```
  The APK then loads your hosted frontend directly (so web UI deploys to `pi3` appear without rebuilding the APK) and uses `/api/v1` relative to that origin.

---

## 1. Icons & Splash Screens

Source assets live in `web/assets/` (derived from the brand mark in [web/public/favicon.svg](../web/public/favicon.svg)):

- `web/assets/icon-only.png` (`1024×1024`) — foreground icon on `#2d5a4c`
- `web/assets/icon-foreground.png` (`1024×1024`) — transparent foreground for Android adaptive icons
- `web/assets/icon-background.png` (`1024×1024`) — solid `#2d5a4c` background for Android adaptive icons
- `web/assets/splash.png` (`2732×2732`) — light splash screen
- `web/assets/splash-dark.png` (`2732×2732`) — dark splash screen (`#141413`)

To regenerate all Android `mipmap-*` (including adaptive icons in `mipmap-anydpi-v26`) and `drawable-*` splash screens:

```bash
cd web
npx @capacitor/assets generate --android \
  --iconBackgroundColor "#2d5a4c" \
  --iconBackgroundColorDark "#2d5a4c" \
  --splashBackgroundColor "#f7f6f2" \
  --splashBackgroundColorDark "#141413"
```

---

## 2. Create a Release Signing Keystore (one-time)

An unsigned release APK will not install on Android. Generate a keystore locally and **never commit it**:

```bash
keytool -genkeypair -v \
  -keystore opentick-release.jks \
  -alias opentick \
  -keyalg RSA \
  -keysize 2048 \
  -validity 10000
```

> **Back up `opentick-release.jks` and both passwords securely.** Android requires in-place updates to be signed with the exact same key; if it is lost, users must uninstall and reinstall to update.

Encode it to base64 for GitHub Actions:

```bash
base64 -w 0 opentick-release.jks
```

---

## 3. Configure GitHub Secrets

Add these 4 repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Value |
| :--- | :--- |
| `ANDROID_KEYSTORE_BASE64` | Output of `base64 -w 0 opentick-release.jks` |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password |
| `ANDROID_KEY_ALIAS` | Key alias (e.g. `opentick`) |
| `ANDROID_KEY_PASSWORD` | Key password (often same as keystore password) |

---

## 4. Gradle Signing & Versioning

[web/android/app/build.gradle](../web/android/app/build.gradle) reads optional environment variables so local debug builds work without secrets and CI builds sign cleanly:

| Env Var | Purpose | Default |
| :--- | :--- | :--- |
| `ANDROID_KEYSTORE_PATH` | Path to `.jks` file | unset (unsigned release) |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password | unset |
| `ANDROID_KEY_ALIAS` | Key alias | unset |
| `ANDROID_KEY_PASSWORD` | Key password | unset |
| `ANDROID_VERSION_CODE` | Integer Android `versionCode` | `1` |
| `ANDROID_VERSION_NAME` | Human-readable `versionName` | `"1.0.0"` |

`release` builds enable R8 (`minifyEnabled true`). [proguard-rules.pro](../web/android/app/proguard-rules.pro) keeps `dev.jarv.opentick.ReminderOverlayPlugin` and the native reminder receivers/services intact so R8 does not strip Capacitor reflection methods.

### Local signed release build

```bash
cd web
npm run build && npx cap sync android
cd android
ANDROID_KEYSTORE_PATH=/path/to/opentick-release.jks \
ANDROID_KEYSTORE_PASSWORD=... \
ANDROID_KEY_ALIAS=opentick \
ANDROID_KEY_PASSWORD=... \
ANDROID_VERSION_CODE=2 \
ANDROID_VERSION_NAME=1.0.1 \
./gradlew assembleRelease
```

Output: `web/android/app/build/outputs/apk/release/app-release.apk`

---

## 5. Automated GitHub Releases

[.github/workflows/release-apk.yml](../.github/workflows/release-apk.yml) triggers on tags matching `v*`:

```bash
git tag v1.0.0
git push origin v1.0.0
```

It builds the web bundle, syncs Capacitor, decodes the keystore, builds a signed `release` APK with `versionName` from the tag and `versionCode` from `github.run_number`, and attaches `opentick-v1.0.0.apk` to a GitHub Release.

---

## Future Follow-up: Public Self-Hosters APK

Before distributing the APK to other self-hosters:

1. **Bundle the frontend locally:** Remove `server.url` from [web/capacitor.config.ts](../web/capacitor.config.ts) so the APK serves `web/dist/` offline from inside the app bundle.
2. **Configurable server URL:** Add a **Server URL** input (and `localStorage` persistence) on the login screen (`AuthView.tsx`) so users can point the app at their own OpenTick backend instead of `https://opentick.jarv.dev/api/v1`.
3. **Update `API_BASE_URL`:** Update [web/src/api/client.ts](../web/src/api/client.ts) and the native `ReminderOverlay` auth config to read the user's configured server URL.
4. **Update `allowNavigation` / network security:** Allow the user's chosen HTTPS domain (and optionally local LAN HTTP for home labs if desired, via a dedicated network security config).
5. **Reproducible / Play Store notes:** For Google Play, switch `assembleRelease` to `bundleRelease` (`.aab`). For F-Droid/IzzyOnDroid, ensure no proprietary blobs and document the reproducible build steps.
