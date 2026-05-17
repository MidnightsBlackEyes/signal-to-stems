# Public Release Checklist

## Safe to publish

- source code
- sanitized screenshots
- public README
- disclaimer and ethics docs
- example config
- architecture and deployment notes

## Do not publish

- downloaded copyrighted audio
- generated stems from material you do not clearly have the right to share
- `data/jobs.json`
- `data/settings.json`
- local zips, logs, and caches
- virtual environments
- private strategy notes
- monetizable internal workflow documents

## Before pushing to GitHub

- replace any absolute personal paths in docs
- confirm `.gitignore` catches runtime data
- use safe example media only
- choose a license
- decide on repo name and public framing
- verify screenshots do not expose personal machine details
- set invite-only password through environment variables instead of checked-in files
