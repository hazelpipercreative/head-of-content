# YouTube channel context

Used to filter outliers down to what is relevant to this client.

## Channel
- **Name:** <channel name, or "none" if they have no channel>
- **Handle:** <@handle>
- **Channel ID:** <UC..., needed by get_channel_videos.py>

## Niche
- **Primary keywords:** <4 terms, used by find_outliers.py --keywords>
- **Adjacent keywords:** <4 terms, used by find_outliers.py --adjacent-keywords>

## Relevance
- **Counts as relevant:** <what a useful video looks like for this client>
- **Does not count:** <what to discard even when it performs well>
