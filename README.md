# Gaming Shorts GUI

**[Squid Studio for Windows](studio/README.md)** is the standalone edition, previously called GamingShorts Studio. Its [source, build scripts and tests](studio/) are separate from the classic Python GUI below. For the Windows launcher, tray and installer, start with the [Studio build instructions](studio/README.md#build-on-windows-x64).

## Classic GUI

A Windows desktop app for turning gameplay recordings into vertical 1080 × 1920 MP4s. The full frame sits over a blurred background. The app preserves the originals and includes Sneaky Squid branding. YouTube starts disconnected.

## Set up on Windows

1. Extract or clone the project into a writable folder. No separate CLI project is needed.
2. Use Python 3.12 or newer with Tkinter, Windows PowerShell and FFmpeg with FFprobe and the libx264 encoder. Python and both FFmpeg tools must be on PATH.
3. Open PowerShell in the project folder and run the checks below. Close the Tk test window after it opens.

~~~powershell
python --version
python -m tkinter
ffprobe -version
ffmpeg -encoders | Select-String libx264
~~~

Double-click **Start.cmd**. It uses the local .venv if available, otherwise the Python installation on PATH. Local editing needs no third-party Python packages. If the window fails to open, run **python studio.py** in PowerShell to see the error.

## Make a Short

- **Whole clips** — Choose one or more MP4s and click **Create Short**. Recordings over three minutes go to Review.
- **Preview & trim…** — Open the timeline for one MP4 and use the steps below.
- **Trim one clip** — Choose one recording. Enter start and absolute end times, such as 00:08 and 00:18 for ten seconds. The selection must be within the recording and at most 180 seconds. Trimmed audio is re-encoded to AAC. Whole clips retain AAC without re-encoding when possible.
- **Start watch** — Choose one game folder. New or changed MP4s directly inside it are queued after 15 seconds of stable size and modification time. Existing files and subfolders are skipped. **Stop watch** allows queued conversions to finish.
- **Conversion queue** — Select a Ready row to play it or open the Shorts folder. Edit its title and description and click **Save draft** before changing rows. **Reload template** restores suggestions. The draft uses the folder name, filename timestamp and selection. Check the time before sharing.

## Pick a range visually

1. Click **Choose MP4s…**, select one recording, then click **Preview & trim…**. The preview shows the source before branding. Sound starts off. The Sound checkbox appears when ffplay is on PATH.
2. Click the timeline to seek. Drag the green **START** and yellow **END** handles, or pause and press **I** and **O** to set the boundaries at the playhead. Use **Space** to play or pause and the arrow keys to move 0.1 seconds.
3. Use **Zoom in** near the playhead for fine adjustments. **Fit timeline** shows the whole recording again. **Reset** selects the first three minutes or the entire recording if shorter.
4. Check both boundaries and the length. The editor limits ranges to 180 seconds and can move the opposite marker to stay within that limit. **Play range** previews just the selection.
5. Click **Use selection** to fill the main trim fields, then **Create Short** to render. **Cancel** leaves the existing times unchanged. The preview runs at 20 fps and does not set the export frame rate.

## Progress and local cleanup

The conversion bar shows file checks, branding, FFmpeg encoding progress and output verification. The YouTube bar shows connection and upload progress. Upload percentages advance as chunks are acknowledged. Small uploads may finish in one step.

**Recycle Short after upload** is enabled by default. Uncheck it before uploading to keep the generated MP4. This preference persists across restarts. It applies to both manual and automatic uploads from this GUI. It does not enable uploads.

After the API returns a video ID, the app checks the generated file against its saved hash and sends it to the Windows Recycle Bin. This can happen before YouTube finishes processing. Keep your source recording until you verify playback. Failed or uncertain uploads, modified files, originals and previous uploads are left alone. Restore recycled clips in Windows if needed.

Keep queue.sqlite locally. It remembers versions, saved drafts and upload attempts. Removing it loses duplicate protection. If branding has too little space, the clip goes to Review. Disable branding and select the clip again.

## Customize branding

Replace channel-logo.jpg with a square image or edit the logo path in branding.json. Set enabled to false to hide the logo and Subscribe graphic. Change the channel name and handle in art.py and metadata.json together. The games mapping uses exact folder names. Keep replacement personal assets out of public commits.

## Optional YouTube setup

Only for publishing, run these commands in the project folder and reopen Start.cmd.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

Enable YouTube Data API v3 in your Google project and configure a desktop OAuth client. Store its JSON outside this folder. Click **YouTube • Disconnected**, enter the expected channel ID beginning with UC and select the client file. Review the requested youtube.readonly and youtube.upload scopes before opening Google. The app checks the channel ID and keeps authorization in memory for this session. Disconnecting does not revoke the Google grant.

**Upload selected** lets you review one Ready item, edit the text and choose private, unlisted or public. Private is the default. Type UPLOAD only to confirm.

**Automatic uploads** starts OFF and requires a connected channel and active local watch. Confirm the folder and template by typing PRIVATE. Up to three new MP4s can upload privately over 30 minutes without individual review. Click again to stop future uploads. An active transfer may finish. Check YouTube Studio for interrupted or uncertain transfers before taking further action.

## Repository privacy

Only explicitly listed files are tracked. Keep credentials, tokens, recordings, logs, databases and local environments outside Git. Review changes to tracked assets, templates and source before publishing.
