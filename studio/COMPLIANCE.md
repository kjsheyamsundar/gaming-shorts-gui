# Squid Studio 0.1.2 · pre-release review

**Hold public distribution.** This local preview has no Google approval or legal certification. Do not publish the installer, push the branch or submit an OAuth verification request automatically. The installed 0.1.1 preview has separate code. Both versions normally use the same Windows data directory. Use an isolated Windows test profile for testing.

## Local changes

- **Before startup** — Studio checks a receipt for the exact privacy document. A changed document requires another decision. Declining exits. A remembered channel can be revoked from this screen. File imports, monitoring, update checks and account resume wait for acceptance. Settings and database initialization are local.
- **Account removal** — An explicit action cancels pending sends and posts the refresh token or access token to Google's revocation endpoint over HTTPS. Google may revoke permissions for other clients in the project too. On failure, Studio removes local credentials, shows a persistent reminder and directs the user to Google permissions. It does not retry with saved secrets. One-time connections lose their tokens on exit. External revocation can only be detected when Studio runs and checks authorization.
- **Local history** — Studio clears YouTube identifiers on revocation and expires old upload links after 29 days on accepted startup and hourly during use. The local upload receipt, title, file path, duplicate guard and video stay. The preview cannot erase offline backups or purge a PC while the app is closed. Review external revocation deadlines, age of legacy records, backup handling and deletion on inactive PCs before distribution. Verify retained fields contain only local data. Expired links can prevent the existing Recycle Bin safeguard from accepting an old export.
- **Uploads** — Review the title, description, destination, privacy, audience and timing. Upload confirmation includes the [section 9.1 certification](https://developers.google.com/youtube/terms/api-services-terms-of-service). The API sends the explicit audience as selfDeclaredMadeForKids. A watch approval is bound to the active channel and saved configuration. The review ticket expires in five minutes. The one-hour automatic window is a product precaution, not a YouTube time limit. Local monitoring can continue. Manual schedules are separate. Keep per-item review enabled for mixed audiences. Confirm the unattended workflow with YouTube before relying on it for distribution.
- **Statistics** — The dashboard shows channel fields and likes and views returned for up to 50 recent videos. Hidden or missing counts are unavailable. There is no calculated channel-wide like sum. Review attribution and branding against [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) and [branding guidance](https://developers.google.com/youtube/terms/branding-guidelines).

## Google verification materials

These are drafts for the maintainer. Do not put personal tokens or credentials into a public page, a demo or a GitHub issue.

1. Confirm a single developer-managed production OAuth project and desktop client for the distributed app. The local developer picker is for testing. Resolve production client provisioning and do not require customers to create their own Cloud projects to access this client. Confirm the final audience and whether any child-directed requirements apply.
2. Use an owner-controlled, verified domain to publish the app homepage, privacy notice and terms. Link them from the homepage. Keep the content consistent with the app. The [public issue tracker](https://github.com/kjsheyamsundar/gaming-shorts-gui/issues) is for general requests only. Warn against posting private information. Confirm a verified Google support contact and developer contact separately.
3. In Google's verification center, review the public name, icon, domain, app audience, redirect behavior, minimum scopes and contacts with the owner. Verify whether incremental or optional permissions are needed for read-only users. Confirm actual scope classifications in the console and complete applicable [brand](https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification) and [sensitive scope](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification) reviews.
4. Review the proposed scope explanations below and prepare a demo using an approved test account. Show the launch screen, privacy policy, channel choice, Google consent screen, selected channel, visible read features, upload review, upload controls, and revocation and deletion. Cover every requested scope. Avoid private recordings. Obtain separate approval before granting, uploading or revoking access on a real account.
5. Check the [YouTube API requirements](https://developers.google.com/youtube/terms/required-minimum-functionality), quota and project audit status. OAuth verification is separate from YouTube API compliance. Verify allowed privacy modes and any audit requirements for the actual production project before making claims about uploads.

### Draft scope explanations

**youtube.readonly** lets the user confirm their own channel, retrieve channel statistics and view their recent uploads with the counts that YouTube makes available. Studio checks the signed-in channel again before sending a video.

**youtube.upload** lets the user upload a local MP4 to the confirmed channel. The user reviews the metadata, visibility and audience or explicitly approves folder rules for a limited session. The local editor works without Google authorization.

## FFmpeg and package review

Keep the all-in-one build on hold. The existing request covers Gyan's FFmpeg 9.0.2 full static Windows build, revision 946fcce07b. Match the actual executables by SHA-256 before relying on the reply.

- ffmpeg.exe · 589e50b766d251afdf181dd664d40bd94407e200b019989fd7468c7d118a28d0
- ffprobe.exe · 02264dfa4f56baaa31e443ece8aa16d397f6b008200e7fd184d22b9009e75fd3

Verify the corresponding sources, linked library versions, changes, build scripts, third-party notices and ongoing availability under [GPLv3 sections 1 and 6](https://opensource.org/license/gpl-3-0). Make the matching source accessible alongside binaries with clear directions. A response alone does not establish compliance. Check all other bundled licenses and any applicable commercial distribution requirements. Review the final installer, hashes, signing, malware scan and update process before any release. A change to the package invalidates earlier binary checks.

## Testing

Run the offline tests documented in [README.md](README.md). The consent suite uses a temporary queue, fake recording bytes, mock API objects and mocked HTTP responses. No live upload, revocation or verification is necessary. Validate all user-facing changes and lifecycle behavior again on a separate Windows profile before replacing a working installation.
