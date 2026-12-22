# Android overlay proof of concept (standalone)

This is a minimal native Android demo for a movable, dismissible floating status card. It is separate from the Valhall Native core and now has a standalone Gradle app module plus a GitHub Actions debug-build check. A successful CI build would confirm compile/package only; it does not equal device testing.

## Build
From this folder, with JDK 17 and Android SDK installed:

```sh
gradle --no-daemon :app:assembleDebug
```

The CI workflow `.github/workflows/android-overlay-prototype.yml` builds the debug APK for PR changes to this prototype and uploads the APK artifact for seven days.

## Files
- `app/src/main/AndroidManifest.xml`: declares the special `SYSTEM_ALERT_WINDOW` permission and private overlay service.
- `app/src/main/java/org/valhall/native/monitor/OverlayLauncherActivity.kt`: launcher with explicit buttons to open Android overlay permission settings, start, and stop the window.
- `app/src/main/java/org/valhall/native/monitor/ShaderMonitorOverlayService.kt`: creates a small `TYPE_APPLICATION_OVERLAY` window, movable by drag and closed with X.
- `settings.gradle.kts`, `build.gradle.kts`, `app/build.gradle.kts`: standalone Gradle project definition.

## Android 13 device test
1. Install the generated debug APK on an Android 13 test device.
2. Open app; grant “Display over other apps” in system settings; return and tap “Iniciar mini janela”.
3. Verify drag, close button, no focus stealing, no unexpected service restart, and correct behavior when app/game is foreground.
4. Stop from launcher and revoke overlay permission in Settings after testing.

## Limitations / safety
- The displayed 50% is a fixed engineering estimate. It does not poll GitHub or measure RAM.
- No foreground notification, boot auto-start, hidden permission flow, credentials, or persistent startup is implemented.
- Overlay permission is special user-granted access; the launcher opens Settings and starts the service only after explicit user action.
- Android background execution and OEM restrictions need device validation.
- This is a prototype—not a release APK. Device interaction, touch handling and Android 13 behavior still need hands-on checks.
