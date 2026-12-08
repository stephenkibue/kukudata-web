# Design

One brand, one palette, one pair of typefaces. The old work had three: the
brand kit (leaf green, Baloo 2), the app (spruce, Bricolage Grotesque) and the
login screen (Fraunces, Outfit). **The app palette below is the one to keep.**
`legacy/docs/kukudata-brand-kit.md` is superseded where it disagrees.

## Intent

The old app was styled as a control room ("Brooder Console"): dark header,
monospaced readouts, status lights. A farmer needs a notebook that answers one
question. Keep the colours. Drop the console.

- Calm, light, high contrast. Readable outdoors.
- One thing per screen. Big numbers, plain labels.
- Warm, never cute. No chicken emoji as decoration, no confetti.
- The illustrated dawn scene from the old login (`SCENE_SVG` in
  `legacy/streamlit/app.py`) may be reused on sign-in. Nowhere else.

## Colour tokens

| Token | Hex | Use | Contrast |
| --- | --- | --- | --- |
| `--spruce` | `#123B2E` | Brand, primary surfaces, nav | White-ish text on it: 12.1 |
| `--bone` | `#F1F3EC` | Page background | |
| `--paper` | `#FBFCF8` | Cards, inputs | |
| `--ink` | `#17241D` | Body text | 14.4 on bone, 15.6 on paper |
| `--muted` | `#566A5E` | Secondary text | 5.2 on bone, 5.6 on paper |
| `--line` | `#E3E7DD` | Dividers, decorative only | 1.2, never the only edge of an input |
| `--line-strong` | `#7E8F84` | Input borders | 3.1 on bone, 3.3 on paper |
| `--yolk` | `#E8A400` | Primary button fill, highlights | Never as text on a light background (2.1) |
| `--yolk-ink` | `#3A2A00` | Text on yolk | 6.5 |
| `--sprout` | `#2F9E5B` | Good-state icons and fills | 3.3 on paper: not for small text |
| `--sprout-text` | `#22794A` | Good-state text | 4.8 on bone, 5.2 on paper |
| `--comb` | `#C4362F` | Problems, destructive actions | 5.2 on paper |

Two values differ from the old app on purpose. `--muted` was `#667A6E`, which
measured 4.1 on bone and failed the 4.5 minimum for small text. `--sprout` was
used for text at 3.3. Ratios above were computed with the WCAG formula.

The old app pinned a light theme because its CSS broke in dark mode. Either
ship light only (set `color-scheme: light`) or define a real dark set. Do not
ship a half-working dark mode. Light only is fine for now.

## Type

| Role | Typeface | Notes |
| --- | --- | --- |
| Headings | Bricolage Grotesque, 600 to 800 | |
| Body and labels | Hanken Grotesk, 400 to 700 | 16 px minimum |
| Numbers | Hanken Grotesk with `font-variant-numeric: tabular-nums` | Drop JetBrains Mono: it was part of the console look |

Self-host the font files so the app opens offline. Subset to Latin. If the
weight of the fonts costs more than about 100 KB, fall back to the system font
for body text: speed on a slow connection matters more than the typeface.

## Layout

- One column, 360 px wide as the baseline. Max width about 480 px, centred.
- 16 px side gutters. No horizontal scrolling anywhere.
- Touch targets 44 px or more. Primary action in the lower half of the screen.
- Inputs 16 px text or larger (smaller text makes iOS zoom the page).
- Number inputs open the numeric keypad (`inputmode="numeric"` or `"decimal"`).
- Steppers for small counts such as deaths. Typing for large ones such as eggs.
- Bottom tab bar with four tabs and text labels.

## States

- Good, warning, problem: always an icon or a word with the colour.
- Loading: show the cached numbers straight away, refresh quietly.
- Offline: a small persistent line, "No signal. Your records are saved on this
  phone." Not an error. Not red.
- Empty: say what to do next in one sentence.
- Errors: what happened, what to do. Never a code or a stack trace.

## Voice

Second person, short, concrete. The farmer's words, not the system's.

| Instead of | Write |
| --- | --- |
| Feed conversion ratio | Feed per kilo gained |
| Mortality | Deaths, birds lost |
| Log completeness | Days recorded |
| Flock, cycle | Batch, day 35 |
| Submit | Save |
| Invalid input | "301 deaths, but only 300 birds are alive. Check the number." |
| Bank dossier | Flock summary |

Swahili sits beside English in `src/i18n/`. Use everyday Kenyan Swahili as
spoken at an agrovet counter, not textbook Swahili. Stephen reviews it.

## Assets

`brand/` holds the icon (SVG, 512, 1024) and the wordmark. The icon uses the
old brand-kit green (`#3D6B4A`). Recolour its background to `--spruce` so the
home-screen icon matches the app. The PWA needs 192 and 512 px PNG icons and a
maskable version with safe padding.
