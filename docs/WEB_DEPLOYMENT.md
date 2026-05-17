# Web Deployment Notes

## The core shift

The local version of this tool writes files to folders on one machine.

A hosted web version works differently:

1. The server resolves the reference, prepares local audio, and runs stem separation.
2. The server stores temporary outputs.
3. The browser downloads a finished zip file when the job is complete.

That is the important browser boundary: a website cannot silently place files wherever it wants on someone else's machine. The normal web-friendly version is a download, not direct arbitrary file writes.

## What users do not need in a hosted version

If this is hosted correctly, users do not need to install:

- `yt-dlp`
- Demucs
- Python
- any local watcher scripts

Those dependencies live on the server.

## What this repo now supports

The current app now exposes a first hosted-friendly pattern:

- user submits a song search or supported track link
- server processes the job
- completed stem jobs expose a `Download stems zip` link
- optional invite-only access can be enabled with environment variables

This is not full production infrastructure yet, but it is the right first move toward a hosted workflow.

## Invite-only mode

The app can now be password-gated by setting:

- `SIGNAL_TO_STEMS_PASSWORD`
- `SIGNAL_TO_STEMS_SESSION_SECRET`

That is a good fit for early networking, portfolio demos, and low-volume trusted sharing before deciding whether a wider public version is worth the risk.

The older `MUSIC_MAGIC_*` names still work for local backward compatibility.

## What still needs to happen before a public web release

### Technical

- move runtime paths to server-safe directories
- add job cleanup for old zips and temp files
- add rate limits and queue limits
- add stronger error handling and retries
- log job durations and failures
- create a simple deployment target

### Ethical / operational

- make the terms and disclaimer visible in the UI
- decide what kinds of inputs are allowed
- decide whether the tool stays private, invite-only, or public
- avoid positioning the project as a loophole around copyright

## Recommended deployment sequence

1. Clean GitHub repo
2. Safe demo video
3. Private hosted prototype
4. Invite-only usage by trusted people
5. Observe abuse risk, costs, and failure modes
6. Decide whether a wider public version is actually wise

## Suggested first hosted version

The safest first hosted version is not "open to everyone forever."

It is:

- password-protected or invite-only
- low-volume
- clearly educational and experimental
- explicit about what the tool is not for
- limited enough that it cannot quietly become a mass extraction service

## ChazMabry.com integration

For the portfolio site, the simplest path is:

1. Publish a case-study section on `/projects`.
2. Link to the GitHub repo once the standalone repo exists.
3. Embed screenshots or a short rights-safe demo video.
4. Add "local live demo by request" language instead of promising public availability.
5. Use a temporary tunnel only when Chaz deliberately starts the local app for a trusted tester.

That gives the project public proof without pretending it is a public product.

## Safest occasional live demo

The safest free path for occasional testing is:

1. Start the local app with invite-only mode enabled.
2. Start a temporary tunnel with Cloudflare Tunnel, Tailscale Funnel, or ngrok.
3. Share the temporary URL and password only with the person testing.
4. Stop the tunnel and local app when the demo is over.

Do not leave the tunnel running unattended.
