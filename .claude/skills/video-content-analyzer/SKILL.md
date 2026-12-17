---
name: video-content-analyzer
description: |
  Analyze short-form videos with Gemini AI to extract hooks, content structure, and replicable patterns.
  Supports Instagram Reels, TikTok, YouTube Shorts, and video files already on disk.

  Use when asked to:
  - Analyze video content for hooks and structure
  - Extract replicable formulas from viral videos
  - Understand why a video performed well
  - Get AI analysis of video content patterns
  - Break down videos saved in a folder, with no scraper involved

  Triggers: "analyze videos", "extract hooks", "video analysis", "analyze reels",
  "what makes this video work", "hook analysis", "content structure analysis",
  "analyze these videos", "teardown", "analyze my videos"
---

# Video Content Analyzer

Analyze short-form videos with Gemini AI to extract hooks, content structure, delivery style, and CTA strategies.

## Prerequisites

- `GEMINI_API_KEY` environment variable
- `google-genai` and `requests` Python packages

## Choosing the model

Google retires models on its own schedule, so a pinned name eventually fails with
a 404 that names its replacement. The default is `gemini-3.5-flash-lite`. Override
it with `--model` or the `GEMINI_MODEL` environment variable, and check what the
current key can actually reach:

```bash
python3 .claude/skills/video-content-analyzer/scripts/analyze_videos.py --list-models
```

A retired model fails identically for every video, so the run stops after the
first one rather than uploading the rest for nothing.

## Long runs, rate limits and busy models

A run of more than a handful of videos can exhaust the key's quota partway
through, and a popular model refuses requests under load. Gemini answers those
with a 429 and a 503, and both pass, so the script waits and retries the upload
or the analysis. A quota refusal starts at 20 seconds and doubles, honoring the
`retryDelay` Google's own error names; a busy model starts at 5, since it
usually clears in seconds. A bad key or a retired model is not retried, because
waiting cannot help either.

If the quota is still refusing after those retries the run stops and writes what
finished, instead of uploading every remaining video just to fail it the same
way. Re-run once the quota resets. Read the partial output with:

```bash
python3 .claude/skills/video-content-analyzer/scripts/show_analysis.py teardown/video-analysis.json
```

Re-running overwrites the output file, so copy a partial result elsewhere first
if it is worth keeping.

## Reading the output

`analyze_videos.py` writes nested JSON. `show_analysis.py` prints it as readable
text: hook technique, opening line, replicable formula, the section breakdown,
delivery, CTA, and the failures with their errors.

The model sometimes answers in prose instead of the JSON it was asked for. That
result is kept under `raw_analysis` and has none of the structured fields. Both
the run and the reader say so explicitly, rather than reporting a success whose
every field is empty. Re-running that video usually returns proper JSON.

## Usage

```bash
python3 .claude/skills/video-content-analyzer/scripts/analyze_videos.py \
  --input outliers.json \
  --output video-analysis.json \
  --platform instagram \
  --max-videos 5
```

### Parameters

| Arg | Description |
|-----|-------------|
| `--input`, `-i` | Input JSON file with outlier posts (required) |
| `--output`, `-o` | Output JSON file for results (required) |
| `--platform`, `-p` | Platform: `instagram`, `tiktok`, `youtube`, or `local` (default: instagram) |
| `--max-videos`, `-n` | Max videos to analyze (default: 5) |
| `--model`, `-m` | Gemini model (default: `gemini-3.5-flash-lite`, or `GEMINI_MODEL`) |
| `--list-models` | List the models this key can reach, then exit |

## Analyzing videos already on disk

This is the only mode that needs no scraper and no paid API, so it is the one to
reach for when `APIFY_TOKEN` and `TUBELAB_API_KEY` are not set. Gemini is the only
key required.

Put the videos in a folder. For any video, an optional sidecar `.txt` file with the
same name supplies its caption, which makes the hook analysis sharper.

```bash
python3 .claude/skills/video-content-analyzer/scripts/build_local_input.py ~/Videos/teardown \
  --output teardown/input.json \
  --source client-name

python3 .claude/skills/video-content-analyzer/scripts/analyze_videos.py \
  --input teardown/input.json \
  --output teardown/video-analysis.json \
  --platform local \
  --max-videos 10
```

`build_local_input.py` takes the folder as its first argument, plus `--output` (required),
`--source` (a label such as a handle or client name) and `--recursive` to include subfolders.
It picks up `.mp4`, `.m4v`, `.mov`, `.webm`, `.mpeg`, `.mpg`, `.avi`, `.wmv` and `.3gp`.

A missing file is reported per video and the run continues with the rest.

**Why a public post link will not work here:** a page URL such as
`instagram.com/reel/...` is a web page, not a video file. The research skills get
direct media URLs from Apify. Without it, download the video first and analyze the
file.

## Input Format

Accepts outlier JSON from platform-specific research skills. Handles both formats:
- Direct list: `[{post1}, {post2}, ...]`
- Wrapped: `{"outliers": [{post1}, {post2}, ...]}`

The script automatically maps platform-specific fields:

| Platform | Video URL Fields | Caption | Username |
|----------|-----------------|---------|----------|
| Instagram | `videoUrl` | `caption` | `ownerUsername` |
| TikTok | `videoUrl`, `video_url`, `webVideoUrl` | `text`, `desc` | `authorUsername` |
| YouTube | `videoUrl`, `url` | `title` | `channelTitle` |
| Local | `videoPath`, `path`, `videoUrl` | `caption`, `title` | `username`, `source` |

**TikTok Note**: The Apify TikTok Scraper returns `webVideoUrl` (the TikTok page URL) rather than a direct video download URL. Gemini will attempt to analyze from this page URL.

## Output

Returns JSON array with analysis for each video:

```json
[
  {
    "post_id": "ABC123",
    "username": "creator",
    "url": "https://...",
    "platform": "instagram",
    "likes": 50000,
    "comments": 1200,
    "views": 500000,
    "analysis": {
      "hook": {
        "technique": "pattern-interrupt",
        "opening_line": "Stop scrolling if you...",
        "attention_grab": "Creates urgency and targets specific audience",
        "replicable_formula": "Stop scrolling if you [pain point]"
      },
      "content_structure": {
        "format": "problem-solution",
        "sections": [...],
        "pacing": "fast",
        "retention_techniques": ["pattern interrupts", "text overlays"]
      },
      "delivery_style": {
        "speaking": "direct-to-camera",
        "energy": "high-energy",
        "text_overlays": true,
        "visual_style": "quick cuts with b-roll"
      },
      "cta_strategy": {
        "type": "follow",
        "cta_text": "Follow for more tips",
        "placement": "end"
      },
      "why_it_works": "..."
    }
  }
]
```

## Hook Techniques

The analyzer identifies these hook types:
- `pattern-interrupt` - Breaks expected patterns
- `question` - Opens with engaging question
- `bold-claim` - Makes surprising statement
- `story-tease` - Hints at compelling narrative
- `visual-shock` - Striking visual opening
- `curiosity-gap` - Creates information gap
- `direct-address` - Speaks to specific audience
- `controversial-take` - Polarizing opinion
- `relatable-pain` - Targets common struggle
- `transformation-preview` - Shows before/after

## Content Formats

- `problem-solution` - Present problem, offer fix
- `listicle` - Numbered tips/items
- `story` - Narrative arc
- `tutorial` - Step-by-step how-to
- `before-after` - Transformation reveal
- `day-in-life` - Lifestyle content
- `reaction` - Response to other content
- `hot-take` - Opinion piece
- `tool-demo` - Product/tool showcase
