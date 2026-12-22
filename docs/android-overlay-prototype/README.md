# Android overlay proof of concept (standalone)

This is a minimal native Android demo for a movable, dismissible floating status card. It is intentionally separate from the Valhall Native app/core and has not been built or device-tested yet.

## Files
- `AndroidManifest.xml`: declares the special `SYSTEM_ALERT_WINDOW` permission and a private overlay service.
- `OverlayLauncherActivity.kt`: launcher with explicit buttons to open Android's overlay permission screen, start, and stop the window.
- `ShaderMonitorOverlayService.kt`: creates a small `TYPE_APPLICATION_OVERLAY` window, movable by drag and closed with X.

## Integrate and test
1. Copy the files into a fresh minimal Android app module with package `org.valhall.native.monitor`; configure a current Android SDK and Gradle project.
2. Install on Android 13 test device.
3. Open app; grant “Display over other apps” in system settings; return and tap “Iniciar mini janela”.
4. Verify drag, close button, no focus stealing, no unexpected service restart, and correct behavior when app/game is foreground.
5. Stop from launcher and revoke overlay permission in Settings after testing.

## Limitations / safety
- The displayed 50% is a fixed project estimate. It does not poll GitHub yet.
- No foreground notification, boot auto-start, hidden permission flow, credentials, or persistent startup is implemented.
- Overlay permission is special user-granted access; the launcher asks the user to open Settings, and service starts only after permission and explicit tap.
- Android background execution and OEM restrictions need device validation.
- This source is a prototype—not a ready-to-install APK, and no claim of successful build or real device test is made.
