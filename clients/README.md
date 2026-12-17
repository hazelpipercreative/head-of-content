# Clients

The research skills were built for one business: a single set of account lists in
`.claude/context/`, and output folders like `instagram-research/2026-12-17_120000/`
with nothing in the path saying who the run was for.

That breaks the moment there is more than one. Two clients' results land in the
same pile, told apart only by timestamp, and switching between them means editing
the shared context files between runs.

This folder fixes that without changing any script. Every fetch script already
accepts `--accounts-file`, and the YouTube channel file is read by the agent
rather than hardcoded, so pointing them at a client's own files is enough.

## Layout

```
clients/
  _template/          copied by scripts/new_client.py, committed
  <client-slug>/      one folder per client, NOT committed
    client.md             who they are, their niche, their channels
    x-accounts.md         handles to watch for this client
    instagram-accounts.md
    tiktok-accounts.md
    youtube-channel.md    their channel and relevance keywords
    research/
      <platform>/<YYYY-MM-DD_HHMMSS>/
        raw.json
        outliers.json
        video-analysis.json
        report.md
```

## Client folders are not committed

**This repository is public.** A client's name, their handles and the accounts
they watch are not ours to publish, and a competitor list reveals positioning.
`.gitignore` therefore excludes every client folder except `_template/`.

The structure ships. The client data stays on the machine that made it. If this
ever needs to be shared across machines, put it in a private repository, not here.

## Starting a client

```bash
python3 scripts/new_client.py "Example Client Name"
```

That creates `clients/medical-life-care-solutions/` from the template. Fill in
`client.md` and whichever account lists apply. A client who is only on LinkedIn
needs no Instagram list; leave the file empty rather than inventing accounts.

## Running research for a client

Point the fetch script at that client's list and send the output to their folder:

```bash
python3 .claude/skills/instagram-research/scripts/fetch_instagram.py \
  --accounts-file clients/<slug>/instagram-accounts.md \
  --output clients/<slug>/research/instagram/$(date +%Y-%m-%d_%H%M%S)/raw.json
```

## What still needs a paid key

Only `video-content-analyzer` runs on a Gemini key alone. The four research
skills need a scraper:

| Skill | Key required |
| --- | --- |
| video-content-analyzer | `GEMINI_API_KEY` |
| x-research | `APIFY_TOKEN` |
| instagram-research | `APIFY_TOKEN` |
| tiktok-research | `APIFY_TOKEN` |
| youtube-research | `TUBELAB_API_KEY` |
| content-planner | all three, it orchestrates the others |

## What is missing

There is no LinkedIn or Facebook support anywhere in this repository. For a
business whose pipeline and client work run through LinkedIn, that is the
largest gap, and no amount of client structure closes it.
