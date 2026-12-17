#!/usr/bin/env python3
"""Print a video-analysis.json file as readable text.

analyze_videos.py writes nested JSON that is painful to read in a terminal.
This prints the hook, structure, delivery and CTA of each analyzed video, and
lists the ones that failed, so a teardown can be skimmed without a JSON viewer.

Usage:
    python3 show_analysis.py teardown/video-analysis.json
"""
import json, sys, textwrap

# Piping this into head or less closes the pipe early; exit quietly instead of
# dumping a BrokenPipeError traceback over the output the user wanted.
try:
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
except (ImportError, AttributeError, ValueError):
    pass

path = sys.argv[1] if len(sys.argv) > 1 else "teardown/video-analysis.json"
with open(path) as f:
    rows = json.load(f)

def g(d, *keys, default=""):
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k, {} if k != keys[-1] else default)
    return d if d not in ({}, None) else default

ok = [r for r in rows if r.get("analysis")]
bad = [r for r in rows if not r.get("analysis")]

print("%d analyzed, %d failed\n" % (len(ok), len(bad)))

for r in ok:
    a = r["analysis"]
    print("=" * 70)
    print(r.get("post_id", "?"))
    print("-" * 70)
    if "raw_analysis" in a:
        # The model answered in prose instead of the JSON it was asked for, so
        # every structured field is missing. Print its words, not a blank form.
        print("The model answered in prose, not JSON, so there are no hook or")
        print("structure fields for this one. What it said:")
        print()
        print(textwrap.fill(str(a["raw_analysis"]).strip(), 68,
                            initial_indent="  ", subsequent_indent="  "))
        print()
        continue
    print("HOOK      %s" % g(a, "hook", "technique"))
    print("  opens   %s" % g(a, "hook", "opening_line"))
    print("  why     %s" % g(a, "hook", "attention_grab"))
    print("  formula %s" % g(a, "hook", "replicable_formula"))
    print("FORMAT    %s, %s pacing" % (g(a, "content_structure", "format"),
                                       g(a, "content_structure", "pacing")))
    secs = g(a, "content_structure", "sections", default=[])
    for s in secs if isinstance(secs, list) else []:
        print("  %3s%%  %-10s %s" % (s.get("duration_pct", "?"), s.get("name", ""),
                                     s.get("description", "")))
    ret = g(a, "content_structure", "retention_techniques", default=[])
    if ret:
        print("  keeps watching: %s" % ", ".join(map(str, ret)))
    print("DELIVERY  %s / %s / overlays=%s" % (g(a, "delivery_style", "speaking"),
                                               g(a, "delivery_style", "energy"),
                                               g(a, "delivery_style", "text_overlays")))
    print("  look    %s" % g(a, "delivery_style", "visual_style"))
    cta = g(a, "cta_strategy", "type")
    print("CTA       %s %s" % (cta, ("- " + str(g(a, "cta_strategy", "cta_text"))) if g(a, "cta_strategy", "cta_text") else ""))
    why = g(a, "why_it_works")
    if why:
        print("WHY       " + "\n          ".join(textwrap.wrap(str(why), 60)))
    print()

for r in bad:
    print("FAILED  %s  %s" % (r.get("post_id", "?"), r.get("error", "no analysis returned")))
