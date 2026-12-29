Squid Studio 0.1.2 | Windows x64 | personal preview

Extract the entire portable ZIP to a short local path before launching
SquidStudio.exe. Or run Setup and launch it from the Start menu.
This unsigned build uses Edge in app mode and Windows PowerShell. Python,
FFmpeg and the Google client libraries are bundled. Close the window to
stay in the tray. Exit from Studio or the tray to stop processing.
Uninstall from Windows Settings > Apps. The queue, settings and exports
stay in %LOCALAPPDATA%\GamingShorts Studio\Data. Open output folder
shows Data\Shorts. Squid Studio reuses your GamingShorts Studio profile.
The classic Python GUI keeps its own separate upload history.

First launch
Review Privacy & terms before using Studio. Decline to exit. Acceptance
is local to your Windows profile. A changed policy needs a new decision.
A saved account resumes only after acceptance. You can revoke access
before accepting or from the YouTube card later.
Sign in with Google to connect a YouTube channel, or continue without
signing in to edit locally. Choose your channel in Google. Studio detects the channel automatically. Decide
whether to remember your account before continuing to Google.
After a successful connection or a skip, Studio opens normally. Existing
saved accounts bypass setup. Settings > Preferences > Preview welcome page
shows the welcome screen without changing your sign-in.

Editing
Use Add recordings to open MP4s in place. A drag and drop instead creates
a separate copy in Data\Imports. Batch select whole clips in Media library.
Use Add range or M in the editor, drag the green handles, or type seconds.
Each range must be at most 180 seconds. Frame stepping uses average FPS.
For a long recording click Smart highlights to scan motion and audio.
The layout preview approximates the branded result. Play the final export
in Queue to check effects, audio and sync. Stream start times alone cannot
measure perceived sync. Set logo, text, backgrounds and game presets under
Branding. Apply presets under Watch folders for each folder. GPU Auto tests
NVENC, QSV and AMF then falls back to CPU. Face detection depends on browser
support. Manual positioning uses percentages. Local captions require your
own trusted whisper.cpp ggml .bin file under Settings.

Automation
Add specific folders in Watch folders. Set upload rules in Auto uploads.
Use Scheduler for limits, timing and scheduled drafts. Check each path and privacy setting.
Save before switching on monitoring. Saving pauses monitoring. Existing
clips are skipped unless requested and always require upload review.
Settings offers separate switches for background monitoring, automatic
uploads and cleanup. Starting uploads also starts monitoring. Stopping
monitoring stops automatic uploads. These restart OFF. Keep Require
approval on to review each item under Queue. Turn it off ONLY if you want
new clips from allowed folders sent automatically. A folder must also opt
into cleanup for unattended uploads. Older apps have separate queues.
Do not watch the same folders with multiple apps. Original recordings
are never deleted. Cleanup uses the Recycle Bin after a returned video ID
and matching privacy, not after YouTube finishes processing. Keep cleanup
OFF until you have reviewed playback. Upload history lists confirmed sends. Storage can recycle individual
confirmed Studio exports. Game mode takes comma-separated process names
including .exe. Backups include paths. Only restore a trusted backup.

YouTube
Choose Connect & remember or Connect once. If asked, choose your private
Google desktop client JSON and review read-only and upload permissions.
Studio shows your YouTube profile picture on confirmation and the dashboard.
Refreshing stats also refreshes the picture. Video branding is separate.
Confirm the detected channel with Use this channel. Cancel if the channel
is incorrect. Disconnect before switching accounts.
Remembered accounts use Windows DPAPI in the current Windows profile.
Studio checks the saved channel and refreshes analytics when you launch
the app. Reopening Studio from the tray also refreshes the current channel.
Refresh channel stats is still available for a manual update or retry.
Automatic uploads and monitoring always start off. Revoke access & clear YouTube data requests Google revocation and removes
local access, channel data and video links. If Google does not confirm,
finish in Google permissions. This can affect other clients in the same
Google project. YouTube videos and local recordings stay in place. Google may require fresh consent. No client
file is supplied. Keep secrets outside the program folder. Review & upload
accepts a title, description, privacy and optional local date/time.
Scheduled sends require Studio running, valid access and an open slot.
Disabling auto uploads does not cancel separately approved schedules.
Cancel those under Scheduler. Exit cancels pending schedules and waiting
work. Nothing can recall an upload already sent. Uncertain results require
manual checking in YouTube Studio. The dashboard displays YouTube channel statistics and individual likes
for recent videos. Local receipts remain after YouTube links expire.
Choose an audience before uploading. Use unattended uploads only for
folders with a single known audience. Consent lasts one hour per run.
Switch off automatic uploads to cancel pending automatic sends.

This is a private test package. License notices under runtime and tools.
FFmpeg full build from Gyan, GPLv3. See tools\README.txt and tools\LICENSE.
Review licenses, corresponding source and signing before redistribution.
