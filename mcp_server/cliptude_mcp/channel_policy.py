"""The channel policy audit kit behind the MCP tool channel_policy_check.

Cliptude's server never fetches, stores or scores anyone's channel: this module is static data shipped with the MCP
package, and the calling agent runs every check itself with its own tools (browser, web fetch, the YouTube Data API,
the owner's YouTube Studio). Built from the Nov 24 2026 briefing on YouTube's templated-content demonetization wave
(claude.ai artifact "Templated Content Wave": ~65 TeamYouTube appeal replies, 21 affected channels, the YPP policy text)
plus YouTube's standing rules (spam and deceptive practices, reused content, altered or synthetic content disclosure,
made for kids, copyright, advertiser-friendly guidelines). Policies change without notice, so every check tells the
agent to read the live policy page and quote it, not this summary.
"""
from __future__ import annotations

from typing import Any

KIT_VERSION = "2026-12-04"

# Every URL fetched and its page title checked on Nov 27 2026 (all 200). 1311392's live text names the sections the
# checks use: "Inauthentic content" (renamed from "repetitious content"), "Generic or Repetitive Content" ("looks like
# it's made with a template", "feel interchangeable from video to video", "image slideshows, templated storylines",
# "AI-generated content made with generic or unoriginal templates"), "Unsatisfying or Off-putting Content" and
# "Reused content" ("applies to your channel as a whole"). The old howyoutubeworks community-guidelines URL was a 404.
POLICIES: list[dict[str, str]] = [
    {"id": "ypp_monetization", "name": "YouTube channel monetization policies (YPP): inauthentic content, generic or "
                                       "repetitive content, unsatisfying or off-putting content, reused content",
     "covers": "What a channel must do to earn: original, authentic content. Generic or repetitive content (looks "
               "made with a template, feels interchangeable from video to video), unsatisfying or off-putting content "
               "(emotionally manipulative formulas, mimicking existing formats), and reused content (other people's "
               "material without significant original commentary or change; judged on the channel as a whole).",
     "url": "https://support.google.com/youtube/answer/1311392"},
    {"id": "ypp_overview", "name": "YouTube Partner Program overview and eligibility",
     "covers": "Eligibility, review, what happens when a channel is removed from YPP and how to reapply or appeal.",
     "url": "https://support.google.com/youtube/answer/72851"},
    # Checked Dec 4 2026: from Feb 1 2027 NEW applicants need 1,000 subscribers plus 8,000 watch hours (365 days) or
    # 20M Shorts views (90 days), double today's 4,000 / 10M; channels already in YPP keep their status. A channel
    # demonetized in Nov 2026 reapplies after 90 days, i.e. after Feb 1, so it meets the new bar (TeamYouTube was
    # asked about exactly this on Nov 30 by a creator whose reapply date was Feb 19 2027).
    {"id": "ypp_changes_2027", "name": "Changes to the YouTube Partner Program (Feb 1 2027 thresholds)",
     "covers": "New entry thresholds from Feb 1 2027 and the modules existing partners must accept by Jan 31 2027.",
     "url": "https://support.google.com/youtube/answer/12843009"},
    {"id": "spam_deceptive", "name": "Spam policy (spam, deceptive practices and scams)",
     "covers": "Misleading titles, thumbnails and descriptions; repetitive or mass uploads; misleading metadata.",
     "url": "https://support.google.com/youtube/answer/2801973"},
    {"id": "synthetic_disclosure", "name": "Disclosing use of GenAI content (altered or synthetic content)",
     "covers": "When realistic AI-made or altered people, places or events must be disclosed at upload.",
     "url": "https://support.google.com/youtube/answer/14328491"},
    {"id": "advertiser_friendly", "name": "Advertiser-friendly content guidelines",
     "covers": "Topics and treatment that limit ads on a video (yellow icon) without demonetizing the channel.",
     "url": "https://support.google.com/youtube/answer/6162278"},
    {"id": "made_for_kids", "name": "Made for kids",
     "covers": "When a video or channel must be set as made for kids, and what that turns off.",
     "url": "https://support.google.com/youtube/answer/9528076"},
    {"id": "community_guidelines", "name": "YouTube's Community Guidelines",
     "covers": "Every content rule (harmful content, misinformation, harassment, spam and more) and how strikes work.",
     "url": "https://support.google.com/youtube/answer/9288567"},
    {"id": "copyright", "name": "Copyright on YouTube",
     "covers": "Using other people's footage, music and images; Content ID claims and copyright strikes.",
     "url": "https://support.google.com/youtube/answer/2797466"},
]

# What TeamYouTube said on X from Nov 25 to Dec 4 2026, read from its public replies (x.com/TeamYouTube/with_replies,
# search "from:TeamYouTube" + the policy words; 263 replies read, 147 creators answered about YPP removal, reinstatement or termination, counted once each; corpus with the creators'
# own posts in research/channel_check/dec04/teamyoutube_replies_nov25_dec04.json). Shipped so the agent can tell the
# owner what the labels mean and what has and has not worked; it is a record, not a rule.
ENFORCEMENT_RECORD: dict[str, Any] = {
    "period": "Nov 25 - Dec 4 2026, TeamYouTube's public replies on X",
    "labels_used": {
        "generic or repetitive content": "42 creators: 'After a manual review, we found that "
                                         "a significant portion of your channel doesn't align with our policies, "
                                         "specifically around generic or repetitive content'",
        "unsatisfying or off-putting content": "49 creators, the most common label in this period; AI-voice story, sleep/healing music, Bible and "
                                               "mythology channels among them",
        "inauthentic content, mass-produced": "4 creators, e.g. Route None on Dec 3: 'in violation of our Inauthentic "
                                              "Content guidelines regarding mass-produced material'. It is the "
                                              "umbrella name (renamed from 'repetitious content' in July 2025) for the "
                                              "same template / interchangeable test, not an upload-count rule",
        "reused content": "6 creators: 'reuploading someone else's content without adding your own original touch'",
    },
    "replies_are_stock_text": "Upheld replies use the same sentences for every channel and name no videos; the "
                              "owner will not get specifics, so the audit has to find the pattern itself.",
    "manual_review_still_misses": "11 creators were put back in YPP in the same 10 days (16 terminations were upheld), several with 'a "
                                  "mistake occurred during the review process': The Resurrectionists (235k subs, "
                                  "generic/repetitive, 3 days after a Partner Manager invite), Bible Chronicles "
                                  "Animation (492k, unsatisfying), Apex Psychology (generic/repetitive), ALScyborg (a "
                                  "nonverbal ALS creator narrating with an AI copy of his own voice; unsatisfying), "
                                  "PopcornSceneAI, Ghost Series, MundoGokuu (a wrong 'related channel' link).",
    "what_the_reinstated_did": ["posted publicly and tagged TeamYouTube with the channel URL and the exact label",
                                "showed the process: a screen recording of scripting, voice and editing, project "
                                "files, research notes",
                                "explained any AI use plainly (e.g. a voice clone of the creator's own voice)"],
    "hand_made_is_not_safe": "Route None (human narrator on camera in one video, original researched scripts, "
                             "After Effects motion design, ~1 upload a month, 2+ years) was removed for generic or "
                             "repetitive content and the appeal and a public request were both upheld. What repeats "
                             "is a fixed house style: one navy/electric-blue palette, glowing map outlines, the same "
                             "text-box and stamp devices and the logo in one corner in every video and thumbnail.",
    "linked_channels": "Dec 4: 'Since one of your channels was suspended from YPP, other channels you own will also "
                       "be suspended, and any new channels will be rejected from YPP'; owners of terminated channels "
                       "may not use, own or create other channels (circumvention).",
}

COLLECT: dict[str, Any] = {
    "channel": [
        "channel URL, name, handle, creation date, subscriber count, total videos",
        "upload dates of the last 30 videos (cadence, gaps, bursts)",
        "other channels the same owner runs (ask the owner: one suspended channel can block YPP on all of them)",
        "monetization status and any policy notices, only if the owner shares them from YouTube Studio > Earn",
    ],
    "per_video": [
        "title, thumbnail (look at the image, not only its URL), length, publish date, description",
        "the first 30 seconds: what is said (transcript or captions) and what is shown",
        "visual style: kinds of shots (footage, stills, slideshow, motion graphics, presenter), layout devices, fonts",
        "voice: same synthetic voice every video? a human face or voice anywhere?",
        "pictures and clips that also appear in other videos of the channel",
        "whether the upload carries the altered or synthetic content label, and the made-for-kids setting",
    ],
    "sample": "the most recent videos (videos_to_sample), plus the 3 most viewed and any video with a policy notice",
}

# How the agent gathers thumbnails, titles, transcripts and screenshots, by the tools it has. All of it runs on the
# agent's side; the shell route is what the kit was tested with (Nov 27 2026, 4 channels x 8 videos).
HOW_TO_COLLECT: dict[str, Any] = {
    "folder_layout": "<work>/<video_id>/thumb.jpg, title.txt, transcript.txt, frames/f05.jpg ... f95.jpg "
                     "(one folder per sampled video); measure_script reads this layout",
    "with_a_shell": [
        "list videos: yt-dlp --flat-playlist --playlist-end N --print \"%(id)s|%(title)s\" <channel_url>/videos",
        "thumbnail: curl -s https://i.ytimg.com/vi/<id>/hqdefault.jpg -o <id>/thumb.jpg",
        "transcript: yt-dlp --skip-download --write-auto-subs --sub-langs en --sub-format vtt -o <id>/cap -- <id>, "
        "then strip the timing lines and tags into transcript.txt",
        "screenshots without downloading the video: url=$(yt-dlp -f \"bv*[height<=360]/b[height<=360]\" -g -- <id>); "
        "for p in 5 15 25 35 45 55 65 75 85 95: ffmpeg -nostdin -ss <duration*p/100> -i \"$url\" -frames:v 1 "
        "-vf scale=480:-2 <id>/frames/f<p>.jpg",
        "pass ids after -- (ids can start with a dash)",
        "in a 'while read' loop over the video list, give ffmpeg -nostdin and yt-dlp </dev/null: otherwise they read "
        "the list's remaining lines and videos are silently skipped (seen in the Nov 27 2026 test)",
    ],
    "with_a_browser_only": [
        "open the channel's Videos tab and read titles, lengths and dates",
        "open each thumbnail at https://i.ytimg.com/vi/<id>/hqdefault.jpg and save or view it",
        "open youtube.com/watch?v=<id>, use '...more' > 'Show transcript' and copy the text",
        "screenshots: open youtube.com/watch?v=<id>&t=<seconds>s, pause, take a screenshot; 6-10 points per video",
    ],
    "with_the_youtube_data_api": "channels.list (uploads playlist) -> playlistItems.list -> videos.list "
                                 "(snippet, contentDetails) for titles, thumbnails, durations and dates; captions "
                                 "need the owner's OAuth",
}

THUMBNAIL_RUBRIC = {
    "look_at": "thumbs_sheet.jpg from measure_script, or all sampled thumbnails side by side",
    "template_questions": [
        "Is the same character, mascot, face or object the subject of most thumbnails?",
        "Is the text in the same place, font, colour and length (e.g. one or two words top right) on most?",
        "Is the composition the same (subject on one side, text on the other, same background type)?",
        "Are logos, badges or frames repeated in the same corners?",
        "Could you swap two thumbnails' topics without anyone noticing a different design?",
    ],
    "policy_questions": [
        "Does each thumbnail show something that is actually in the video?",
        "Sexual, graphic, gory or shocking images? (advertiser-friendly, Community Guidelines)",
        "Realistic AI images of real people or events that did not happen?",
        "Other creators' or brands' artwork used without permission?",
    ],
    "verdict": "see TEMPLATE_SCORE: count yes answers over these and the frames template questions together",
}

# Tested Nov 27 2026, blind: Sonnet 5.5 got only these rubric questions and one channel's thumbs_sheet + frames_sheet
# (8 recent videos), no names, for 19 channels listed as demonetized in the Nov 2026 wave and 3 monetized controls
# (MagnatesMedia, Johnny Harris, Moon). Yes answers over the 9 template questions: controls 2, 1, 1; hit channels 3 or
# more in 12 of 19 (63%; 12 of 17 without the two later reinstated, Lumz Cinema and The Paint Explainer). Its own
# per-rubric verdicts were worse (7 of 19 hits "risk", every control "watch"), so the kit scores by the count.
# Missed: mostly photoreal AI-cinema channels (Hyrion: 1 yes for one hero on every thumbnail), where the copyright
# questions flagged franchise characters instead (Saint Seiya, Star Wars, Street Fighter, Batman/Freddy Krueger).
TEMPLATE_SCORE = {
    "count": "yes answers over thumbnail_rubric.template_questions (5) and frames_rubric.template_questions (4)",
    "risk": 3, "watch": 2,
    "rule": "3 or more yes: risk; 2: watch; 0-1: pass. Judge most of the sampled items, not the best one. Answer "
            "each question on what repeats across videos, not on whether one video is good.",
}

FRAMES_RUBRIC = {
    "look_at": "frames_sheet.jpg (one row per video) or 6-10 screenshots per video",
    "template_questions": [
        "Do all videos use one drawing or footage style, one recurring character and one palette?",
        "Is the screen mostly still images with a voice (a slideshow)?",
        "Do the same layouts, title cards or graphic devices recur at the same points of every video?",
        "Do the same clips or pictures appear in several videos? (frames_reused in measure_script)",
    ],
    "policy_questions": [
        "Graphic violence, sexual content, dangerous acts or shocking imagery?",
        "Realistic AI-made people, places or events that need the altered or synthetic content label?",
        "Other channels' watermarks, TV logos or film footage without commentary?",
        "Minors in risky situations, or content aimed at kids not set as made for kids?",
        "Does the video show what the title and thumbnail promise?",
    ],
}

SCRIPT_REVIEW = {
    "read": "transcript.txt of each sampled video: the whole of 3 videos, the first 2 minutes of the rest",
    "template_questions": [
        "Does every script open with the same kind of line (same hook shape, same first sentence pattern)?",
        "Is the section structure the same in every video (same beats in the same order, same closing line)?",
        "Is narration recycled between videos? (openings_alike / scripts_alike in measure_script)",
        "Same situation, same outcome, new names (template storylines)?",
    ],
    "policy_questions": [
        "Medical, financial or legal claims stated as fact without a source?",
        "Misinformation on elections, health or major events?",
        "Hate, harassment or attacks on identifiable people?",
        "Paid promotion without disclosure?",
        "Text read out from someone else's article or book without commentary (reused content)?",
    ],
}

REPORT_FORMAT = {
    "overall": "low | medium | high, with one sentence why",
    "sections": ["thumbnails", "titles", "scripts", "visuals (frames)", "channel (uploads, linked channels)",
                 "disclosure and metadata"],
    "each_finding": "verdict (pass/watch/risk), video ids, what was seen or measured (quote numbers from "
                    "measure_script), the live policy line it relates to with its URL, the fix",
    "end_with": "the three fixes that lower the risk most, and what could not be checked",
}

CHECKS: list[dict[str, Any]] = [
    {"id": "interchangeable_videos", "policy": "ypp_monetization", "weight": "high",
     "question": "Do the channel's videos feel interchangeable from one to the next?",
     "evidence": "TeamYouTube's appeal replies in Nov 2026 judged this across several videos of one channel, not one "
                 "video at a time; hand-made channels were not exempt. Route None (original scripts, human voice, "
                 "After Effects, monthly uploads) lost YPP in Nov 2026 for generic or repetitive content on the "
                 "strength of one fixed house style (see enforcement_record).",
     "how_to_check": "Lay out the sampled videos side by side: titles, thumbnails, first 30 s, length, structure of "
                     "the script (hook, sections, ending), visual style and voice.",
     "red_flags": [
         "most titles follow one formula with the topic swapped in",
         "most thumbnails share one layout (same text position, same face/object placement, same colours)",
         "every video opens with the same line shape or the same first shot",
         "lengths cluster within a few percent of each other",
         "same voice, same music bed and same graphic devices in every video, with only the words changing",
         "the same situation and outcome repeated (template storylines)",
         "one fixed house style in every video and thumbnail (one palette, the same graphic devices, the logo in the "
         "same corner) even when the work is original: a strong brand reads as a template to a quick review",
         "no human face or voice anywhere on the channel",
     ],
     "fixes": ["vary title shapes and thumbnail layouts across uploads", "vary length within the format",
               "rotate the opening, the section structure and the ending", "change visual devices between videos",
               "add a human element: a presenter, the owner's own voice or a talking-head intro",
               "keep the brand in the logo, voice and name, and change palette, graphic devices and thumbnail layout "
               "from story to story"]},
    {"id": "lookalike_channels", "policy": "ypp_monetization", "weight": "high",
     "question": "Does the channel look like other channels made with the same tool or formula?",
     "evidence": "The Nov 2026 wave hit many channels built on one engine's look; cloning another channel's formula "
                 "was a common thread.",
     "how_to_check": "Find 3-5 channels in the same niche (search the niche's top keywords) and compare thumbnails, "
                     "openings and visual style with this channel's.",
     "red_flags": ["the videos could be swapped with another channel's without a viewer noticing",
                   "the same graphic style, fonts and transitions as other channels on the same tool",
                   "the same title and thumbnail formula as a niche outlier channel"],
     "fixes": ["give the channel its own visual identity: its own Look, colours, fonts and logo",
               "do not reuse another channel's settings or template as is"]},
    {"id": "reused_assets", "policy": "ypp_monetization", "weight": "medium",
     "question": "Do the same clips, pictures or other people's material recur, or appear without transformation?",
     "how_to_check": "Note distinctive clips and pictures in each sampled video and look for repeats across videos; "
                     "check third-party material (clips, other creators' videos, news footage) for added commentary "
                     "or change.",
     "red_flags": ["the same stock clip or portrait in several videos",
                   "long stretches of someone else's footage with narration that only describes it",
                   "compilations without original commentary"],
     "fixes": ["source new pictures for each video", "add analysis or commentary over borrowed material",
               "keep a source list per video"]},
    {"id": "low_effort_formats", "policy": "ypp_monetization", "weight": "medium",
     "question": "Are videos image slideshows or text-to-speech over stills with little original work?",
     "how_to_check": "Estimate the share of runtime that is a still picture with a voice and no other change.",
     "red_flags": ["mostly static images with a synthetic voice", "on-screen text that only repeats the narration",
                   "no visible editing decisions (every shot the same length and move)"],
     "fixes": ["mix footage, motion graphics and stills", "write original scripts with a point of view"]},
    {"id": "unsatisfying_content", "policy": "ypp_monetization", "weight": "medium",
     "question": "Could viewers find the videos unsatisfying or off-putting (low quality, misleading, padded)?",
     "how_to_check": "Watch the first minute and a middle minute of 3 videos: does the video deliver what the title "
                     "and thumbnail promise? Are there visible AI errors, padding or filler?",
     "red_flags": ["the title or thumbnail promises something the video does not show",
                   "padding to reach a length", "garbled AI pictures or voices"],
     "fixes": ["make the packaging match the content", "cut filler", "replace broken pictures"]},
    {"id": "upload_volume", "policy": "spam_deceptive", "weight": "medium",
     "question": "Does the upload pattern look like mass production, especially on a new channel?",
     "how_to_check": "From the upload dates: videos per week, bursts on one day, and channel age.",
     "red_flags": ["several long videos a day on a channel under 3 months old", "bursts followed by silence",
                   "dozens of uploads in the first weeks"],
     "fixes": ["about three uploads a week on a new channel", "irregular gaps rather than a fixed burst schedule"]},
    {"id": "linked_channels", "policy": "ypp_overview", "weight": "high",
     "question": "Does the owner run other channels that are, or could be, suspended or demonetized?",
     "evidence": "TeamYouTube replies in Nov-Dec 2026: one suspended channel blocks YPP for every channel the owner "
                 "holds, and new channels are rejected; a wrong 'related channel' link was also reversed as a review "
                 "mistake (MundoGokuu, Dec 2), so ask YouTube which channel it means.",
     "how_to_check": "Ask the owner which channels share the account, AdSense or CMS, and their status.",
     "red_flags": ["a suspended or terminated channel on the same account or AdSense",
                   "many near-identical channels under one owner"],
     "fixes": ["fix or retire the risky channels first", "keep channels distinct from each other",
               "if YouTube links a channel the owner does not know, ask TeamYouTube which one; check for old test "
               "channels and anyone with Manager access whose account may be compromised"]},
    {"id": "synthetic_disclosure", "policy": "synthetic_disclosure", "weight": "medium",
     "question": "Are realistic AI-made or altered people, places or events disclosed?",
     "how_to_check": "List shots that show a realistic person, place or event made or altered with AI and check the "
                     "upload's altered or synthetic content label.",
     "red_flags": ["realistic AI people or events with no disclosure"],
     "fixes": ["turn on the disclosure at upload when the policy page says it applies"]},
    {"id": "metadata", "policy": "spam_deceptive", "weight": "medium",
     "question": "Do titles, thumbnails, descriptions and tags describe the video truthfully?",
     "how_to_check": "Compare each sampled title and thumbnail with what the video shows; read descriptions and tags.",
     "red_flags": ["clickbait that the video never pays off", "keyword-stuffed descriptions or tags",
                   "thumbnails showing people or events not in the video"],
     "fixes": ["rewrite packaging to match the video"]},
    {"id": "copyright_music", "policy": "copyright", "weight": "medium",
     "question": "Is every clip, picture and music track licensed, original or clearly fair use?",
     "how_to_check": "Check Content ID claims in Studio (owner) and the sources of music and footage.",
     "red_flags": ["Content ID claims or strikes", "commercial music without a licence", "unlicensed footage",
                   "fan films or AI videos built on franchise characters (most AI-cinema channels hit in Nov 2026)",
                   "an AI tool's watermark left on frames"],
     "fixes": ["use licensed or library music", "keep licences and sources per video"]},
    {"id": "advertiser_friendly", "policy": "advertiser_friendly", "weight": "low",
     "question": "Do topics or treatment limit ads (profanity, violence, shocking images, sensitive events)?",
     "how_to_check": "Skim scripts and thumbnails for the advertiser-friendly categories.",
     "red_flags": ["graphic images in thumbnails", "strong profanity early in the video"],
     "fixes": ["tone down thumbnails and openings", "this limits ads per video; it is not channel demonetization"]},
    {"id": "made_for_kids", "policy": "made_for_kids", "weight": "low",
     "question": "Is the made-for-kids setting right for the audience?",
     "how_to_check": "Compare the setting with the content's audience (cartoons, toys, nursery themes).",
     "red_flags": ["child-directed content set as not made for kids"], "fixes": ["set it correctly at upload"]},
    {"id": "appeal_records", "policy": "ypp_overview", "weight": "low",
     "question": "Could the owner prove the channel's own work in an appeal?",
     "evidence": "Appeals are reviewed internally and a rejection means a 90-day wait before reapplying (TeamYouTube, "
                 "Nov 2026); a reapplication after Feb 1 2027 meets the doubled thresholds (ypp_changes_2027). The "
                 "channels reinstated in Nov-Dec 2026 had shown their process (enforcement_record).",
     "how_to_check": "Ask whether scripts, sources, project files and edit history are kept per video.",
     "red_flags": ["no records of scripts, sources or edits"],
     "fixes": ["keep scripts, source lists and project files for every upload",
               "record a short screen capture of making one video (script, voice, edit) to attach to an appeal",
               "if the 90 days end after Feb 1 2027, check the channel meets 8,000 watch hours or 20M Shorts views "
               "before reapplying"]},
]

SCORING = {
    "per_check": "pass, watch or risk, with the video ids and the observation behind it",
    "overall": "high risk if any high-weight check is risk; medium if two or more checks are risk or any high-weight "
               "check is watch; otherwise low",
    "report": [
        "overall risk and one sentence why",
        "each check: verdict, evidence (video ids, what was seen), the live policy line it relates to, with its URL",
        "the three fixes that would lower the risk most, in order",
        "what could not be checked (Studio-only data the owner did not share)",
    ],
}

CLIPTUDE_LEVERS = [
    {"for": ["interchangeable_videos", "lookalike_channels"],
     "lever": "give each channel its own Look and brand kit (list_looks, create_brand_kit, update_template) and do "
              "not share one template across channels"},
    {"for": ["interchangeable_videos"],
     "lever": "vary duration, thumbnail reference (thumbnail_reference_url) and title shape per upload"},
    {"for": ["interchangeable_videos", "low_effort_formats"],
     "lever": "write an original script (custom script) or record the owner's own voiceover (voiceover_path)"},
    {"for": ["interchangeable_videos"],
     "lever": "add a human element with a Talking Head or Avatar Video template"},
    {"for": ["reused_assets"],
     "lever": "upload the channel's own media to the library (start_library_upload) and use it in plan jobs"},
    {"for": ["appeal_records"],
     "lever": "keep each video's script and plan (get_job, get_plan) with the upload"},
]


def measure_script() -> str:
    """channel_similarity.py's source, for the agent to save and run on its own machine."""
    from pathlib import Path
    return (Path(__file__).with_name("channel_similarity.py")).read_text(encoding="utf-8")


def audit_kit(channel_url: str | None = None, videos_to_sample: int = 10, focus: list[str] | None = None,
              include_script: bool = True) -> dict[str, Any]:
    """The audit as instructions and a rubric for the calling agent. No network, no account data."""
    known = {c["id"] for c in CHECKS}
    unknown = [f for f in focus or [] if f not in known]
    if unknown:
        return {"error": f"unknown check ids: {', '.join(unknown)}", "check_ids": sorted(known)}
    checks = [c for c in CHECKS if not focus or c["id"] in focus]
    used = {c["policy"] for c in checks}
    return {
        "kit_version": KIT_VERSION,
        "channel_url": channel_url,
        "who_runs_it": "You, the agent, run every step below with your own tools and the channel owner's access. "
                       "Cliptude's server does not fetch, store or score the channel; nothing about it is sent to "
                       "Cliptude by this tool.",
        "before_you_start": [
            "Open every policy URL below and read the live text; policies change without notice. Quote the live "
            "text in the report, not this kit's summaries.",
            f"Collect thumbnails, titles, transcripts and screenshots for the {videos_to_sample} most recent videos, "
            "the 3 most viewed and any video with a policy notice ('how_to_collect').",
            "If you can run Python, save 'measure_script' as channel_similarity.py and run it on the folder: it "
            "measures reused thumbnails and frames, title formulas and script overlap, and writes thumbs_sheet.jpg "
            "and frames_sheet.jpg.",
            "LOOK at the thumbnails and the screenshots yourself and answer the rubrics: the numbers cannot tell "
            "whether thumbnails share one template (character, text position, layout); your eyes can.",
            "Read the scripts against 'script_review'.",
            "Ask the owner for YouTube Studio data you cannot see (monetization status, notices, Content ID claims, "
            "other channels on the account).",
        ],
        "policies": [p for p in POLICIES if p["id"] in used or not focus],
        "collect": COLLECT,
        "how_to_collect": HOW_TO_COLLECT,
        "thumbnail_rubric": THUMBNAIL_RUBRIC,
        "template_score": TEMPLATE_SCORE,
        "frames_rubric": FRAMES_RUBRIC,
        "script_review": SCRIPT_REVIEW,
        "checks": checks,
        "enforcement_record": ENFORCEMENT_RECORD,
        "scoring": SCORING,
        "report_format": REPORT_FORMAT,
        **({"measure_script": measure_script()} if include_script else {}),
        "cliptude_levers": [lv for lv in CLIPTUDE_LEVERS if any(c["id"] in lv["for"] for c in checks)],
        "limits": "This is a self-check, not a ruling: YouTube's reviewers decide, automated enforcement also hits "
                  "careful channels, and a clean result is not a guarantee. It is not legal advice.",
    }
