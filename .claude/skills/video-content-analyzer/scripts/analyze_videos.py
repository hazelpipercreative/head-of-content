#!/usr/bin/env python3
"""
Analyze short-form videos with Gemini AI.
Supports Instagram Reels, TikTok, and YouTube Shorts.
Focuses on content structure, hooks, and replicable patterns.
"""

import json
import argparse
import os
import io
import time
import re
from pathlib import Path

# Conditional imports
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from google import genai
    from google.genai import types
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Models are retired on Google's schedule, not this repo's, so a hardcoded name
# eventually fails with a 404 naming its replacement. Override with the
# GEMINI_MODEL environment variable or --model, and use --list-models to see
# what the current key can actually reach.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)

# Platform-specific field mappings
PLATFORM_MAPPINGS = {
    "instagram": {
        "video_url": ["videoUrl"],
        "post_id": ["shortCode", "id"],
        "caption": ["caption"],
        "username": ["ownerUsername"],
        "url": ["url"],
        "likes": ["likesCount"],
        "comments": ["commentsCount"],
        "views": ["videoViewCount", "videoPlayCount"],
        "is_video": lambda p: (
            p.get('videoUrl') and (
                p.get('type', '').lower() == 'video' or
                p.get('productType', '').lower() == 'clips' or
                p.get('isVideo')
            )
        ),
    },
    "tiktok": {
        "video_url": ["videoUrl", "video_url", "webVideoUrl"],
        "post_id": ["id", "video_id"],
        "caption": ["text", "desc", "caption", "description"],
        "username": ["authorUsername", "author", "authorMeta.name", "username"],
        "url": ["webVideoUrl", "url"],
        "likes": ["diggCount", "likes", "likesCount"],
        "comments": ["commentCount", "comments", "commentsCount"],
        "views": ["playCount", "plays", "viewCount", "views"],
        "is_video": lambda p: bool(get_field(p, ["videoUrl", "video_url", "webVideoUrl"])),
    },
    "youtube": {
        "video_url": ["videoUrl", "url"],
        "post_id": ["videoId", "id"],
        "caption": ["title", "description"],
        "username": ["channelTitle", "channel", "author"],
        "url": ["url", "videoUrl"],
        "likes": ["likeCount", "likes"],
        "comments": ["commentCount", "comments"],
        "views": ["viewCount", "views"],
        "is_video": lambda p: True,  # YouTube results are always videos
    },
    "local": {
        # Videos already on disk or at a direct media URL, with no scraper involved.
        "video_url": ["videoPath", "path", "videoUrl"],
        "post_id": ["id", "name"],
        "caption": ["caption", "title", "text"],
        "username": ["username", "source", "author"],
        "url": ["url", "videoPath", "path"],
        "likes": ["likesCount", "likes"],
        "comments": ["commentsCount", "comments"],
        "views": ["views", "viewCount"],
        "is_video": lambda p: bool(get_field(p, ["videoPath", "path", "videoUrl"])),
    },
}

VIDEO_ANALYSIS_PROMPT = '''Analyze this short-form video focusing on CONTENT STRUCTURE and HOOK TECHNIQUE.

CAPTION/TITLE CONTEXT:
{caption}

Analyze the video and return a JSON object with this exact structure:

{{
    "hook": {{
        "technique": "<one of: pattern-interrupt, question, bold-claim, story-tease, visual-shock, curiosity-gap, direct-address, controversial-take, relatable-pain, transformation-preview>",
        "opening_line": "<exact words or description of what's said/shown in first 3 seconds>",
        "attention_grab": "<why this hook works - be specific about the psychological trigger>",
        "replicable_formula": "<template version of this hook that could be adapted, e.g. 'If you [action], you're [consequence]'>"
    }},
    "content_structure": {{
        "format": "<one of: problem-solution, listicle, story, tutorial, before-after, day-in-life, reaction, transformation, hot-take, tool-demo>",
        "sections": [
            {{
                "name": "<section name like 'Hook', 'Problem', 'Solution', 'CTA'>",
                "duration_pct": <percentage of video>,
                "description": "<what happens in this section>"
            }}
        ],
        "pacing": "<one of: rapid-fire, fast, moderate, slow>",
        "retention_techniques": ["<list techniques used to keep viewers watching>"]
    }},
    "delivery_style": {{
        "speaking": "<one of: direct-to-camera, voiceover, text-only, mixed, no-speech>",
        "energy": "<one of: high-energy, conversational, calm-authority, urgent>",
        "text_overlays": <true/false>,
        "visual_style": "<description of editing style, transitions, b-roll usage>"
    }},
    "cta_strategy": {{
        "type": "<one of: comment-keyword, link-bio, follow, save, share, dm, none>",
        "cta_text": "<exact CTA if present>",
        "placement": "<where in video the CTA appears>"
    }},
    "why_it_works": "<2-3 sentence analysis of why this content performs well>"
}}

Focus on ACTIONABLE insights that could be replicated. Be specific about techniques.
Return ONLY valid JSON, no other text.'''


def get_field(post: dict, field_names: list, default=None):
    """Get field value trying multiple possible field names."""
    for name in field_names:
        # Handle nested fields like "authorMeta.name"
        if '.' in name:
            parts = name.split('.')
            value = post
            for part in parts:
                if isinstance(value, dict):
                    value = value.get(part)
                else:
                    value = None
                    break
            if value is not None:
                return value
        elif name in post and post[name] is not None:
            return post[name]
    return default


def extract_post_data(post: dict, platform: str) -> dict:
    """Extract normalized data from a post using platform mapping."""
    mapping = PLATFORM_MAPPINGS.get(platform, PLATFORM_MAPPINGS["instagram"])

    return {
        "video_url": get_field(post, mapping["video_url"]),
        "post_id": get_field(post, mapping["post_id"], "unknown"),
        "caption": get_field(post, mapping["caption"], ""),
        "username": get_field(post, mapping["username"], "unknown"),
        "url": get_field(post, mapping["url"], ""),
        "likes": get_field(post, mapping["likes"], 0) or 0,
        "comments": get_field(post, mapping["comments"], 0) or 0,
        "views": get_field(post, mapping["views"], 0) or 0,
        "engagement_score": post.get('_engagement_score', 0),
        "engagement_rate": post.get('_engagement_rate', 0),
    }


def is_video_post(post: dict, platform: str) -> bool:
    """Check if post is a video using platform-specific logic."""
    mapping = PLATFORM_MAPPINGS.get(platform, PLATFORM_MAPPINGS["instagram"])
    is_video_fn = mapping.get("is_video", lambda p: bool(get_field(p, mapping["video_url"])))
    return is_video_fn(post)


def parse_response(text: str) -> dict:
    """Parse Gemini response, handling markdown code blocks."""
    json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
    if json_match:
        text = json_match.group(1)
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"raw_analysis": text}


def download_video(video_url: str, timeout: int = 60) -> bytes:
    """Download video from URL."""
    response = requests.get(video_url, timeout=timeout)
    response.raise_for_status()
    return response.content


MIME_TYPES = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpeg",
    ".avi": "video/x-msvideo",
    ".wmv": "video/x-ms-wmv",
    ".3gp": "video/3gpp",
}


def guess_mime_type(source: str) -> str:
    """Guess a video mime type from a file name or URL, defaulting to mp4."""
    suffix = Path(str(source).split("?")[0]).suffix.lower()
    return MIME_TYPES.get(suffix, "video/mp4")


# Gemini answers a spent quota with 429 / RESOURCE_EXHAUSTED, and a busy model
# with 503 UNAVAILABLE. Both pass. Without a retry a long run keeps going,
# uploading every remaining video just to fail it the same way, so the whole run
# has to be repeated. Back off instead, and give up only after it stays shut.
RATE_LIMIT_MARKERS = ("RESOURCE_EXHAUSTED", "429", "rate limit", "quota")

# A busy model and a brief server fault both clear on their own, usually in
# seconds. Retrying one costs a wait; not retrying costs the video.
TRANSIENT_MARKERS = ("UNAVAILABLE", "503", "500", "INTERNAL",
                     "high demand", "deadline exceeded", "504")


def is_rate_limited(exc) -> bool:
    """True when an exception looks like a quota or rate-limit refusal."""
    text = str(exc).lower()
    return any(marker.lower() in text for marker in RATE_LIMIT_MARKERS)


def is_transient(exc) -> bool:
    """True when an exception looks like a passing overload or server fault."""
    text = str(exc).lower()
    return any(marker.lower() in text for marker in TRANSIENT_MARKERS)


def is_retryable(exc) -> bool:
    """True when waiting and trying again could plausibly succeed."""
    return is_rate_limited(exc) or is_transient(exc)


def retry_delay_from(exc, default: int) -> int:
    """Seconds Google asked us to wait, when its error names a retryDelay."""
    match = re.search(r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+)", str(exc))
    if match:
        return min(int(match.group(1)), 120)
    return default


def call_with_retry(fn, label: str, attempts: int = 4):
    """Run fn, retrying refusals that a wait could clear, with a growing wait.

    A quota refusal needs a long wait; a busy model usually clears in seconds,
    so it starts shorter. Anything else (a bad key, a retired model) raises at
    once, because waiting cannot help it.
    """
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as e:
            if not is_retryable(e) or attempt == attempts:
                raise
            quota = is_rate_limited(e)
            base = 20 if quota else 5
            wait = retry_delay_from(e, base * (2 ** (attempt - 1)))
            reason = "Rate limited" if quota else "Model busy"
            print(f"    {reason} on {label}, waiting {wait}s "
                  f"(attempt {attempt}/{attempts - 1})...")
            time.sleep(wait)


def upload_video_to_gemini(client, video_bytes: bytes, display_name: str,
                           mime_type: str = 'video/mp4'):
    """Upload video bytes to Gemini File API."""
    buffer = io.BytesIO(video_bytes)
    file = client.files.upload(
        file=buffer,
        config=types.UploadFileConfig(
            mime_type=mime_type,
            display_name=display_name
        )
    )
    return file


def wait_for_processing(client, file, timeout: int = 300):
    """Wait for Gemini to process uploaded file."""
    start = time.time()
    while time.time() - start < timeout:
        file = client.files.get(name=file.name)
        if file.state.name == "ACTIVE":
            return file
        elif file.state.name == "FAILED":
            raise RuntimeError(f"File processing failed: {file.name}")
        time.sleep(5)
    raise TimeoutError(f"File processing timeout: {file.name}")


def list_models(client) -> list[str]:
    """Return the models this key can call generateContent on."""
    names = []
    for model in client.models.list():
        actions = getattr(model, "supported_actions", None) or []
        if not actions or "generateContent" in actions:
            names.append(model.name)
    return names


def analyze_video(client, video_source, caption: str, model: str = None) -> dict:
    """Analyze video with Gemini."""
    prompt = VIDEO_ANALYSIS_PROMPT.format(caption=caption[:1000] if caption else "No caption")

    response = client.models.generate_content(
        model=model or GEMINI_MODEL,
        contents=[video_source, prompt],
        config=types.GenerateContentConfig(
            response_modalities=["TEXT"],
            # JSON mode: without it the model sometimes writes loose JSON
            # (unquoted keys) that cannot be parsed.
            response_mime_type="application/json",
        ),
    )

    if response.candidates and response.candidates[0].content:
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'text') and part.text:
                return parse_response(part.text)

    return {"error": "No response from Gemini"}


def analyze_videos(outliers: list[dict], platform: str = "instagram", max_videos: int = 5,
                   model: str = None) -> list[dict]:
    """
    Analyze top outlier videos with Gemini AI.

    Args:
        outliers: List of outlier posts from any platform
        platform: Platform name for field mapping (instagram, tiktok, youtube)
        max_videos: Maximum number of videos to analyze

    Returns:
        List of analysis results for each video.
    """
    if not GEMINI_AVAILABLE:
        print("Error: google-genai package not installed")
        print("  Install with: pip install google-genai")
        return []

    if not REQUESTS_AVAILABLE:
        print("Error: requests package not installed")
        return []

    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("Error: GEMINI_API_KEY not set")
        return []

    client = genai.Client(api_key=api_key)
    model = model or GEMINI_MODEL
    print(f"Using model: {model}")

    # Filter to videos only using platform-specific logic
    video_posts = [p for p in outliers if is_video_post(p, platform)][:max_videos]

    if not video_posts:
        print("No video content found in outliers")
        return []

    print(f"Analyzing {len(video_posts)} {platform} videos with Gemini AI...")
    results = []

    for i, post in enumerate(video_posts, 1):
        data = extract_post_data(post, platform)
        video_url = data["video_url"]

        if not video_url:
            print(f"  [{i}/{len(video_posts)}] Skipping - no video URL")
            continue

        print(f"  [{i}/{len(video_posts)}] Analyzing @{data['username']} - {data['post_id']}...")

        result = {
            "post_id": data["post_id"],
            "username": data["username"],
            "url": data["url"],
            "platform": platform,
            "engagement_score": data["engagement_score"],
            "engagement_rate": data["engagement_rate"],
            "likes": data["likes"],
            "comments": data["comments"],
            "views": data["views"],
        }

        is_remote = str(video_url).startswith(('http://', 'https://'))
        local_path = None
        if not is_remote:
            local_path = Path(str(video_url)).expanduser()
            if not local_path.is_file():
                print(f"    Skipping - file not found: {local_path}")
                result['error'] = f"file not found: {local_path}"
                results.append(result)
                continue

        try:
            # Remote URLs: hand Gemini the URL directly first, it is cheaper.
            if is_remote:
                try:
                    analysis = analyze_video(client, video_url, data["caption"], model)
                    if 'error' not in analysis and 'raw_analysis' not in analysis:
                        result['analysis'] = analysis
                        hook = analysis.get('hook', {}).get('technique', 'analyzed')
                        print(f"    Done: {hook}")
                        results.append(result)
                        time.sleep(2)
                        continue
                except Exception:
                    print(f"    Direct URL failed, trying upload...")

            # Upload path: the fallback for remote, and the only route for local files.
            if local_path is not None:
                video_bytes = local_path.read_bytes()
                print(f"    Read {len(video_bytes) / 1024 / 1024:.1f} MB from disk")
            else:
                video_bytes = download_video(video_url)
                print(f"    Downloaded {len(video_bytes) / 1024 / 1024:.1f} MB")

            file = call_with_retry(
                lambda: upload_video_to_gemini(
                    client, video_bytes, f"{platform}_{data['post_id']}",
                    guess_mime_type(video_url)),
                "upload")
            print(f"    Uploaded, processing...")

            file = wait_for_processing(client, file)
            analysis = call_with_retry(
                lambda: analyze_video(client, file, data["caption"], model),
                "analysis")
            result['analysis'] = analysis

            # The model sometimes answers in prose instead of the JSON it was
            # asked for. Say so, rather than reporting Done on a result whose
            # every field is empty.
            if 'raw_analysis' in analysis:
                print("    Done, but the model answered in prose, not JSON."
                      " Its text is kept under raw_analysis.")
            else:
                hook = analysis.get('hook', {}).get('technique', 'analyzed')
                print(f"    Done: {hook}")

            # Cleanup
            try:
                client.files.delete(name=file.name)
            except:
                pass

            results.append(result)
            time.sleep(2)

        except Exception as e:
            print(f"    Error: {e}")
            result['error'] = str(e)
            results.append(result)
            if "NOT_FOUND" in str(e) and model in str(e):
                print(f"\n  The model {model} is not available to this key.")
                print("  Google's error above names its replacement. Re-run with:")
                print("    --model <name>, or GEMINI_MODEL=<name>")
                print("  See what this key can reach with: --list-models")
                break
            if is_rate_limited(e):
                done = sum(1 for r in results if 'analysis' in r)
                print(f"\n  Quota is still refusing requests after retrying.")
                print(f"  Stopping here with {done} analyzed, rather than uploading")
                print(f"  the remaining videos just to fail them the same way.")
                print(f"  What finished is written to the output file below.")
                print(f"  Wait for the quota to reset, then re-run.")
                break

    successful = sum(1 for r in results if 'analysis' in r)
    unstructured = sum(1 for r in results
                       if 'raw_analysis' in (r.get('analysis') or {}))
    print(f"Successfully analyzed {successful}/{len(video_posts)} videos")
    if unstructured:
        print(f"  {unstructured} of those came back as prose, not JSON, so they"
              f" have no hook or structure fields. Re-running usually fixes it.")

    return results


def main():
    parser = argparse.ArgumentParser(description='Analyze short-form videos with Gemini AI')
    parser.add_argument('--input', '-i',
                        help='Input JSON file with outlier posts')
    parser.add_argument('--output', '-o',
                        help='Output JSON file for video analysis results')
    parser.add_argument('--platform', '-p', default='instagram',
                        choices=['instagram', 'tiktok', 'youtube', 'local'],
                        help='Platform for field mapping (default: instagram)')
    parser.add_argument('--max-videos', '-n', type=int, default=5,
                        help='Maximum videos to analyze (default: 5)')
    parser.add_argument('--model', '-m', default=None,
                        help=f'Gemini model to use (default: {GEMINI_MODEL}, '
                             'or set GEMINI_MODEL)')
    parser.add_argument('--retry-failed', action='store_true',
                        help='Keep the good results already in --output and '
                             'analyze only the videos that errored, came back '
                             'as prose, or are missing')
    parser.add_argument('--list-models', action='store_true',
                        help='List the models this API key can reach, then exit')

    args = parser.parse_args()

    if args.list_models:
        if not GEMINI_AVAILABLE:
            raise SystemExit("google-genai is not installed")
        api_key = os.environ.get('GEMINI_API_KEY')
        if not api_key:
            raise SystemExit("GEMINI_API_KEY not set")
        try:
            for name in list_models(genai.Client(api_key=api_key)):
                print(name)
        except Exception as e:
            raise SystemExit(f"Could not list models: {e}")
        return

    if not args.input or not args.output:
        raise SystemExit("--input and --output are required (or use --list-models)")

    print(f"Loading outliers from: {args.input}")
    with open(args.input, 'r') as f:
        data = json.load(f)

    # Handle both list format and dict with 'outliers' key
    if isinstance(data, dict) and 'outliers' in data:
        outliers = data['outliers']
    else:
        outliers = data
    print(f"Loaded {len(outliers)} outlier posts")
    data_list = list(outliers)

    # --retry-failed: a long local run can lose a few videos to a busy model or
    # a prose answer. Redo only those, instead of re-uploading every file.
    kept = {}
    if args.retry_failed and Path(args.output).is_file():
        with open(args.output, 'r') as f:
            previous = json.load(f)
        for r in previous:
            a = r.get('analysis')
            if a and 'error' not in a and 'raw_analysis' not in a and 'error' not in r:
                kept[str(r.get('post_id'))] = r
        todo = [p for p in outliers
                if str(extract_post_data(p, args.platform)['post_id']) not in kept]
        print(f"Keeping {len(kept)} good results from {args.output}; "
              f"retrying {len(todo)}")
        outliers = todo
        args.max_videos = len(todo)
    elif args.retry_failed:
        print(f"No earlier results at {args.output}; analyzing everything")

    new_results = analyze_videos(outliers, args.platform, args.max_videos, args.model)

    if kept:
        # Merge, keeping the order the videos had in the input file.
        by_id = dict(kept)
        for r in new_results:
            by_id[str(r.get('post_id'))] = r
        order = [str(extract_post_data(p, args.platform)['post_id']) for p in data_list]
        results = [by_id[i] for i in order if i in by_id]
        results += [r for i, r in by_id.items() if i not in set(order)]
    else:
        results = new_results

    # Save results
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nVideo analysis saved to: {args.output}")


if __name__ == '__main__':
    main()
