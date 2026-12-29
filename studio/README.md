# Squid Studio for Windows

**0.1.2 local preview. Public release on hold.** See [compliance checks](COMPLIANCE.md) and [privacy and terms](app/privacy.html).

Studio makes 1080 × 1920 Shorts from MP4 recordings with the full gameplay centered over a blurred background. Preview and trim clips on a timeline, adjust branding, review titles and descriptions, and track export progress in Queue. The classic [Python GUI](../README.md#classic-gui) remains a separate project.

This directory contains source for the Windows preview. The launcher uses a private loopback server, Microsoft Edge in app mode and a Windows tray icon. The portable build includes its own Python runtime. No installer, OAuth client, channel session, recordings or queue are in Git.

## Build on Windows x64

Use a clean standard 64-bit CPython installation (tested with 3.15, including Tcl/Tk), Windows PowerShell, Edge and the .NET Framework 4.x x64 C# compiler. Use a static FFmpeg build with libx264, ffprobe, LICENSE and README.txt. The notices can be in the tools directory or its parent.

1. Open PowerShell in this `studio` directory.
2. Use a new, empty dependency directory. The first command downloads Python packages from PyPI. Build only from trusted inputs. The build copies the standard runtime and this dependency folder into the application.
3. Replace the FFmpeg example path with the folder containing both executables.

```powershell
python -m pip install --target .\build-deps -r requirements.txt
python build.py --deps .\build-deps --tools ".\ffmpeg\bin" --out .\dist
```

Use a new output directory for each build. The script compiles the launcher, checks bundled imports, verifies the ZIP and prints SHA-256 checksums. Extract the whole portable ZIP and launch **SquidStudio.exe**, or run the unsigned **SquidStudio-Setup.exe** to install for the current Windows user. The installer creates desktop and Start menu shortcuts. Review licensing, corresponding source requirements and code signing before redistributing binaries.

## Upgrading from GamingShorts Studio

Version 0.1.1 renames the standalone app to **Squid Studio**. Exit the old version from the tray first. For an installer upgrade, remove the old app from Windows Installed apps before running the new setup. For a portable upgrade, extract **SquidStudio-Portable.zip** into a new folder. Keep your existing data directory in place.

Squid Studio keeps the original GamingShorts Studio data directory, protected sign-in, queue and output paths. The classic GUI has its own independent queue. Google consent may still show the existing OAuth project name.

## First run

Review the policy and accept to continue or decline to exit. A changed policy requires a fresh decision. Studio resumes a previously remembered sign-in only after acceptance. Open **Privacy & terms** to review the policy or see deletion instructions. Choose an audience for each scheduled or immediate upload. Unattended permission applies to the reviewed rules and channel for one hour. Stopping it leaves manual schedules intact. Local monitoring can continue.


- Choose **Skip** to edit locally. Select a recording, choose a whole clip or set ranges of up to 180 seconds, and review the rendered MP4 in Queue. Original recordings stay in place.
- **Branding** controls the public Sneaky Squid logo, text and layout. Choose your own logo and text or disable branding. Change the defaults in [metadata.json](app/metadata.json) before building for another channel. Review the title and description before each upload.
- **Watch folders** selects sources. **Auto uploads** controls which folders can send new exports and their visibility. **Scheduler** manages timing and limits. Monitoring and automatic uploads start off. Keep approval on and privacy private while testing. Separately approved scheduled uploads must be canceled in Scheduler.
- Keep cleanup off until you have reviewed playback. Cleanup moves eligible exports to the Recycle Bin after YouTube returns a video ID and matching privacy. This can happen before processing finishes.
- Closing the window can leave Studio in the tray. Use **Exit Squid Studio** to quit. The [operating guide](README.txt) covers additional features and limits.

## Optional YouTube connection

For independent development only, use your own Google Cloud project with YouTube Data API v3 enabled, a configured OAuth consent screen and a desktop client. Keep the downloaded JSON outside the repository. Select it in the picker, or put one `client_secret_*.json` in `Documents\GamingShortsPrivate` under your Windows profile.

Sign in with Google and review the requested `youtube.readonly` and `youtube.upload` permissions. Verify the detected channel name, handle and picture before choosing **Use this channel**. A missing picture does not prevent confirmation. Connect once or use **Connect & remember** to protect the saved sign-in with Windows DPAPI for the current user. The dashboard refreshes channel statistics on launch and shows per-video likes on recent uploads. The channel picture is independent of the export logo.

**Revoke access & clear YouTube data** attempts immediate Google revocation, cancels pending sends and clears local YouTube data. If Google does not confirm, finish in Google permissions. Other applications using the same OAuth project may lose access too. Studio builds on the same Windows account share `%LOCALAPPDATA%\GamingShorts Studio\Data`, including settings, queue, sign-in and the `Shorts` output folder. Uninstalling leaves this data in place. Avoid running two copies against the same data or watch folders.

## Offline tests

From this directory, run the following in a fresh PowerShell window with the build dependencies prepared above. Tests use mock API clients and temporary data. The sign-in test uses Windows DPAPI with synthetic values. No real Google login is needed.

```powershell
$env:PYTHONPATH = (Resolve-Path .\build-deps).Path
Get-ChildItem tests\*.py | ForEach-Object {
    python -B $_.FullName
    if ($LASTEXITCODE -ne 0) { throw "Test failed" }
}
```
