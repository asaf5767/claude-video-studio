# The five rules (Studio 2)

Every video the studio makes follows these five rules, in every look. A look card sets the flavor (colors, fonts, caption style, sound); where a card line and a rule disagree, **the rule wins**. They are what keeps a reel from looking like a template.

| # | Rule | What to do | Why it works |
| --- | --- | --- | --- |
| 1 | **Cut every silence** | Talking head: the default cut is `tight`. Drop every pause between sentences, false starts and "אממ". Join pieces with plain cuts, never a transition effect between takes. Faceless: no dead frame between scenes. | Even half a second of nothing feels slow on a phone. |
| 2 | **One font** | One font family for the whole video: captions, titles and labels. Use weight and size for emphasis, not a second family. No italic, no decorative or handwritten fonts. Captions stay plain: no outline + shadow + glow stacks. | Mixing fonts is the fastest way to look cheap. |
| 3 | **Real material, straight and big** | The creator's own screenshots and screen recordings go in flat, large (at least ~80% of the frame width) and still long enough to read. No flying, floating, spinning, 3D tilt, rounded corners, device frames or drifting while it is on screen. Never invent a screenshot or product UI. | The viewer wants to read it, not chase it. |
| 4 | **One motion style** | Pick one way things enter and leave (for example a short fade-up, or a quick scale-in) and one easing, and use them for every overlay in the video. Same duration range throughout. | Words that keep jumping and flying in different ways tire the eye. |
| 5 | **Leave parts unedited** | Plan some beats as **plain**: just the creator talking (or, faceless, just the caption on the calm background), no graphic, no zoom, no sound effect. Captions stay on. About a third of the video is plain, and the hook and the call to action are usually edited. | When some parts are just you talking, the edited parts stand out. |

## In the plan (storyboard)

Every beat in `frames.json` carries `"edit": "plain"` or `"edit": "edited"`, so the creator sees in the studio which parts stay simple. A plain beat's `note` says so in plain words ("רק את/ה מדבר/ת, בלי תוספות").

## Check

After `hf.py check` passes, run the rules check on the composition and fix what it reports before rendering:

```bash
python "<studio>/scripts/check_rules.py" "projects/<id>/versions/v01"
```

It reads `index.html` and reports, in JSON, the font families used, rounded corners or 3D transforms on images and videos, how many different easings the timeline uses, and how much of the video has no overlay at all (the plain share). `"ok": false` lists each problem; fix it, or, if a problem is deliberate (the creator asked for it in a note), write why in `STATUS.md`. The check reads the code only: look at the stills too.

## When the creator asks for something else

A creator's explicit note or choice ("add a second font for the title", "keep the pauses") wins over a rule for that project. Do it, and note it in `STATUS.md`.
