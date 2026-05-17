# Signal to Stems

Signal to Stems is an artist-built music study tool that separates audio into stems for learning, reference, and creative analysis.

It is designed as a practical portfolio prototype showing how AI/audio tools can support musicians without replacing the human artist.

## What It Does

The current prototype can:

- accept an artist/song search or supported track link
- resolve a likely reference track
- prepare local audio for processing
- separate audio into stems with Demucs
- organize stems into per-track folders
- create downloadable stem zip exports for browser-based demos
- optionally protect the app behind an invite-only password

This is a working local prototype, not a public stem-extraction service.

## Why I Built It

I built this from lived experience as a musician, producer, writer, and DIY operator who spent years fighting the same recurring obstacles: money, access, gear, studio time, band logistics, sample-hunt labor, and the gap between imagination and execution.

Signal to Stems is one small answer to that pressure. It helps turn a reference into something studyable: drums, bass, vocals, and other parts that can support learning, arrangement analysis, personal practice, and creative research.

The project belongs to a long line of music technology that helped one person do more with limited resources:

- tape decks
- drum machines
- samplers
- MPCs
- Fruity Loops
- Ableton
- bedroom recording
- remix culture
- DIY internet distribution
- AI-assisted creative workflows

## Screenshots And Demo

Screenshots and a short demo video should use self-created, public-domain, or clearly licensed audio.

Suggested demo assets:

- one screenshot of the local web interface
- one screenshot of a completed stem job
- one screenshot of the organized output folder
- one short video showing the workflow from reference input to downloadable stems

Do not publish downloaded copyrighted audio or generated stems from material you do not have the right to share.

## Local Installation

Requirements:

- macOS or Linux
- Python 3.11+
- `ffmpeg`
- `yt-dlp`
- Demucs runtime, installed in the project-specific `.demucs-venv`

Set up the web app:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The Demucs runtime is intentionally separate from the web app environment because the audio stack is heavier than the FastAPI app.

## Local Run

Start the app:

```bash
./scripts/start_server.sh
```

Open:

```text
http://127.0.0.1:8000
```

Stop the app:

```bash
./scripts/stop_server.sh
```

For direct development:

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

## Invite-Only Mode

For a private demo, set environment variables before starting the server:

```bash
export SIGNAL_TO_STEMS_PASSWORD="your-invite-password"
export SIGNAL_TO_STEMS_SESSION_SECRET="a-long-random-secret"
```

The older `MUSIC_MAGIC_*` names are still supported locally for backward compatibility.

If `SIGNAL_TO_STEMS_PASSWORD` is set, visitors must enter the invite password before using the app.

See:

- [`.env.example`](.env.example)
- [`docs/WEB_DEPLOYMENT.md`](docs/WEB_DEPLOYMENT.md)

## Ethics And Rights-Respecting Use

This project is intended for rights-respecting study, education, personal practice, arrangement analysis, and creative learning.

Users are responsible for only processing audio they own, created, licensed, or otherwise have permission to use.

This tool is not:

- a rights-clearing system
- a piracy tool
- a public extraction service
- a replacement for musicians
- permission to sell unauthorized derivatives
- permission to pass off someone else's work as your own

Nothing in this repository is legal advice.

Read:

- [`ETHICS.md`](ETHICS.md)
- [`DISCLAIMER.md`](DISCLAIMER.md)

## Known Limitations

- Separation quality depends heavily on the source recording.
- Dense guitars, cymbals, reverb tails, and live audio can still create artifacts.
- The current app is designed for local or invite-only use, not high-volume public traffic.
- Browser downloads work through zip exports; a hosted website cannot silently place stems into arbitrary folders on another person's computer.
- Upload support is not part of the current public prototype.
- Rights, licensing, and clearance remain the user's responsibility.

## Roadmap

Near-term portfolio steps:

- publish a clean standalone GitHub repo
- add screenshots using safe demo material
- record a short rights-safe demo video
- add a ChazMabry.com project page or project section
- keep live use limited to local demos or trusted invite-only testing

Later possibilities:

- upload support for user-owned audio files
- clearer job progress states
- old job cleanup
- stronger queue/rate limits for private hosted testing
- deeper Ableton workflow experiments

## Tools And Credits

Signal to Stems is built with:

- Python
- FastAPI
- Jinja templates
- `yt-dlp`
- `ffmpeg`
- Demucs
- local file watching
- simple HTML/CSS

Source separation uses Demucs. Media retrieval and format handling rely on `yt-dlp` and `ffmpeg`.

## Built By

Built by Chaz Mabry as part of Roark Media Collective.

Roark Media Collective is the larger creative system around music, writing, worldbuilding, publishing, ethical AI practice, artist tools, and future creative technology services.

Project home:

- [chazmabry.com](https://www.chazmabry.com)

## Status

Working prototype / portfolio proof.

Useful already. Not finished. Not neutral.
