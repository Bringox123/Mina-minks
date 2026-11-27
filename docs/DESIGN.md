# Mina Minks: Design Specification

> Companion to `IMPLEMENTATION.md`. That file covers *how it works*; this one covers *how it looks, reads and feels*.
> **Platform:** responsive web (mobile-first), built in HTML + CSS + Vanilla JS, served by Django.
> **Brand line from the live site:** *"Luxury should feel personal."* Every design decision below should serve that line.

---

## Table of Contents

1. [Design principles](#1-design-principles)
2. [Users and their moments](#2-users-and-their-moments)
3. [Brand and voice](#3-brand--voice)
4. [Colour](#4-colour)
5. [Typography](#5-typography)
6. [Spacing, grid and layout](#6-spacing-grid--layout)
7. [Shape, elevation and texture](#7-shape-elevation--texture)
8. [Iconography and imagery](#8-iconography--imagery)
9. [Motion](#9-motion)
10. [Components](#10-components)
11. [Screens (wireframes and specs)](#11-screens)
12. [The AI consultant: conversation design](#12-the-ai-consultant--conversation-design)
13. [Timetable: the double-booking UX](#13-timetable--the-double-booking-ux)
14. [Mina's dashboard](#14-minas-dashboard)
15. [States: empty, loading, error, offline](#15-states-empty-loading-error-offline)
16. [UX copy library](#16-ux-copy-library)
17. [Accessibility](#17-accessibility)
18. [Responsive behaviour](#18-responsive-behaviour)
19. [CSS architecture and naming](#19-css-architecture--naming)
20. [Design QA checklist](#20-design-qa-checklist)

---

## 1. Design Principles

| # | Principle | What it means in practice |
|---|---|---|
| 1 | **Personal, not generic** | Speak to *her* ("your set", "your refill window"); the AI asks about her, then recommends one thing, not ten |
| 2 | **Show the look before the menu** | Photos lead; prices and durations support. People choose lashes with their eyes |
| 3 | **Calm luxury** | Generous whitespace, few colours, one primary action per screen. No clutter, no loud badges |
| 4 | **Honest availability** | Booked times are *visible* but unmistakably unavailable. Never let her pick something she can't have |
| 5 | **Never a dead end** | Every screen has a clear next step and a way back. Errors always offer an alternative |
| 6 | **Thumb-first** | Primary actions live in the bottom third on mobile; tap targets ≥ 44 px |

When two options conflict, pick the one that makes her feel more looked-after.

---

## 2. Users and Their Moments

| User | Context | Primary need | Design response |
|---|---|---|---|
| **First-timer** | Found Mina on Instagram, on her phone, unsure what "Hybrid" means | "Which one is right for me?" | Lookbook first; AI consultant one tap away; plain-language descriptions |
| **Returning client** | Knows her set, wants a refill fast | "Get me in within 2–3 weeks" | "Book your refill" shortcut; refill window shown; minimal steps |
| **Mina (provider)** | Between clients, phone or laptop | "Who's next, and what changed?" | Day timeline at a glance; one-tap status updates |

**Emotional curve to design for:** curious → unsure → reassured (AI) → excited (picking a time) → confident (confirmation) → cared-for (aftercare).

---

## 3. Brand and Voice

### 3.1 Personality

**Elegant · warm · confident · personal.** Like a skilled artist who is also your friend. She doesn't sound like a corporate receptionist or an over-excited influencer.

### 3.2 Voice rules

| Do | Don't |
|---|---|
| "Let's find your look." | "Browse our extensive service catalogue." |
| "This time was just taken. Here are the closest openings." | "Error 409: Slot conflict." |
| "Keep them dry until Friday, 11:45." | "Avoid water exposure for 48 hours post-procedure." |
| Short sentences. One idea each. | Exclamation marks everywhere!!! |
| Use "you" and "your". | Use "the client" or "users". |

- **Emoji:** at most one, sparingly, in the AI's greeting only (e.g. ✨). None in UI chrome.
- **Currency format:** `GH₵ 280` (symbol, thin space, number). Durations: `1 h 30 min`.
- **Dates:** `Wed 3 Dec` in UI; `Wednesday, 3 December 2026` on confirmation.
- **Times:** 24-hour `10:00` in the grid (compact); add "am/pm" only if Mina prefers. Confirm with her.

### 3.3 Logo and wordmark

Use Mina Minks' existing logo with her permission. If no vector file is available in time, set the wordmark in the display serif (§5): **Mina Minks** in regular weight, letter-spacing `0.02em`, never stretched, never recoloured outside ink/cream/gold.

---

## 4. Colour

The live site's theme colour is near-black `#0b0a0b`. The palette pairs it with warm neutrals and a muted gold to feel luxurious without being flashy. **All pairs below were contrast-checked against WCAG 2.1.**

### 4.1 Core palette

| Token | Hex | Role |
|---|---|---|
| `--color-ink` | `#0b0a0b` | Primary text on light; hero/nav/footer backgrounds; primary button fill |
| `--color-ink-soft` | `#1c1a1b` | Raised surfaces on dark (cards in dark sections, chat header) |
| `--color-cream` | `#f7f1ea` | Page background |
| `--color-sand` | `#ede4da` | Secondary surface: cards, input backgrounds, section bands |
| `--color-blush` | `#e8c7c0` | Accent surface: chips, "Recommended" ribbon, AI message bubbles |
| `--color-gold` | `#b8925a` | Decorative accent and fills **only** (selected slot, dividers, icons on dark). **Not for text on cream** |
| `--color-gold-deep` | `#7f6033` | Gold-coloured **text and links on light backgrounds** |
| `--color-gold-bright` | `#d9a441` | Focus ring and highlights on dark backgrounds |
| `--color-muted` | `#6b625d` | Secondary text on cream (captions, durations) |
| `--color-muted-on-dark` | `#a39a95` | Secondary text on ink |
| `--color-success` | `#2f6b4f` | Confirmation ticks, "Available" dot |
| `--color-danger` | `#9b2c2c` | Errors, destructive actions (cancel booking) |

### 4.2 Verified contrast pairs

| Foreground on Background | Ratio | Passes for |
|---|---|---|
| ink on cream | 17.6 : 1 | all text |
| cream on ink-soft | 15.4 : 1 | all text |
| ink on blush | 12.6 : 1 | all text |
| ink on gold (button label) | 6.9 : 1 | all text |
| gold on ink | 6.9 : 1 | all text |
| gold-bright on ink | 8.8 : 1 | all text / focus |
| muted-on-dark on ink | 7.2 : 1 | all text |
| danger on cream | 6.7 : 1 | all text |
| success on cream | 5.6 : 1 | all text |
| muted on cream | 5.3 : 1 | body text |
| gold-deep on cream | 5.2 : 1 | body text / links |
| muted on sand | 4.7 : 1 | body text (just passes; don't go smaller than 14 px) |
| ⚠️ gold on cream | **2.6 : 1** | **fails**: never use for text |
| ⚠️ sand on cream | 1.1 : 1 | borders need `--color-line` instead |

Add `--color-line: rgba(11,10,11,0.12)` for hairline borders on cream, and `rgba(247,241,234,0.14)` on ink.

### 4.3 Usage ratio

Roughly **70% cream/sand, 20% ink, 8% blush, 2% gold**. Gold is jewellery: a little goes a long way.

### 4.4 Slot-state colours (see §13)

| State | Fill | Border | Text |
|---|---|---|---|
| Available | cream | line | ink |
| Hover/focus | sand | ink | ink |
| Selected / held by you | gold | gold | ink |
| Booked | sand | none | muted, struck through + "Booked" |
| Unavailable (too soon/closed) | transparent | dashed line | muted |

---

## 5. Typography

### 5.1 Typefaces

| Role | Family | Fallback stack | Why |
|---|---|---|---|
| Display (headings, wordmark, prices on cards) | **Cormorant Garamond** (500, 600) | `"Playfair Display", Georgia, serif` | High-contrast serif = editorial luxury |
| Body & UI | **DM Sans** (400, 500, 600) | `"Inter", system-ui, sans-serif` | Clean, friendly, very legible at small sizes |

Load from Google Fonts with `display=swap`, or self-host in `static/fonts/` (better for flaky hackathon Wi-Fi). Only load the weights listed.

### 5.2 Type scale (mobile → desktop)

Use `clamp()` so sizes grow fluidly between 360 px and 1280 px viewports.

| Token | Mobile | Desktop | Font / weight | Line-height | Use |
|---|---|---|---|---|---|
| `--text-display` | 40 px | 64 px | Display 500 | 1.05 | Hero headline only |
| `--text-h1` | 32 px | 44 px | Display 500 | 1.1 | Page titles |
| `--text-h2` | 24 px | 32 px | Display 600 | 1.2 | Section titles, service name on detail |
| `--text-h3` | 18 px | 20 px | Body 600 | 1.3 | Card titles, form section labels |
| `--text-body` | 16 px | 17 px | Body 400 | 1.55 | Paragraphs, chat |
| `--text-small` | 14 px | 14 px | Body 400/500 | 1.45 | Meta (duration, captions) |
| `--text-micro` | 12 px | 12 px | Body 600, UPPERCASE, `0.08em` tracking | 1.3 | Eyebrows, badges ("RECOMMENDED", "BOOKED") |
| `--text-price` | 22 px | 24 px | Display 600, tabular figures | 1 | Prices |

**Rules**
- Body text never below 16 px on mobile (also prevents iOS zoom-on-focus in inputs).
- Max line length ~65 characters (`max-width: 65ch`) for paragraphs.
- Use `font-variant-numeric: tabular-nums` for times and prices so columns align in the slot grid and compare table.
- Headings in sentence case: "Find your look", not "Find Your Look".

---

## 6. Spacing, Grid and Layout

### 6.1 Spacing scale (4-point base)

| Token | Value | Typical use |
|---|---|---|
| `--space-1` | 4 px | icon–label gap |
| `--space-2` | 8 px | chip padding, tight stacks |
| `--space-3` | 12 px | input padding, slot gap |
| `--space-4` | 16 px | card padding (mobile), page gutter (mobile) |
| `--space-5` | 24 px | card padding (desktop), between related blocks |
| `--space-6` | 32 px | between sections inside a page |
| `--space-7` | 48 px | section padding (mobile) |
| `--space-8` | 72 px | section padding (desktop) |

### 6.2 Grid

| Breakpoint | Min width | Columns | Gutter | Page margin | Content max |
|---|---|---|---|---|---|
| `sm` (default) | 0 | 4 | 16 px | 16 px | 100% |
| `md` | 640 px | 8 | 20 px | 32 px | 100% |
| `lg` | 1024 px | 12 | 24 px | auto | 1120 px |

### 6.3 Layout patterns

- **Stack** (vertical rhythm with consistent gaps) for most content.
- **Card grid:** `auto-fill` with min card width ~260 px for services and looks.
- **Split view** (lg only): timetable on the left (7 cols), booking summary sticky on the right (5 cols).
- **Sticky action bar** (sm/md): fixed bottom bar holding the primary CTA + selection summary, with safe-area padding (`env(safe-area-inset-bottom)`).

---

## 7. Shape, Elevation and Texture

| Token | Value | Use |
|---|---|---|
| `--radius-sm` | 8 px | chips, slots, inputs |
| `--radius-md` | 14 px | cards, buttons |
| `--radius-lg` | 24 px | sheets, chat panel, hero image |
| `--radius-pill` | 999 px | pill buttons, quick replies |

**Elevation:** soft and warm, never grey-blue.

| Token | Shadow | Use |
|---|---|---|
| `--shadow-1` | `0 1px 2px rgba(11,10,11,.06), 0 2px 8px rgba(11,10,11,.04)` | cards at rest |
| `--shadow-2` | `0 6px 24px rgba(11,10,11,.10)` | hover, sticky bars, dropdowns |
| `--shadow-3` | `0 16px 48px rgba(11,10,11,.18)` | modals, chat panel |

**Texture (optional polish):** a very subtle film-grain noise overlay (≤ 4% opacity) on ink sections, and a thin gold hairline (`1px solid var(--color-gold)`) under section eyebrows. Skip if time is short.

---

## 8. Iconography and Imagery

### 8.1 Icons

- One outline icon set, **1.5 px stroke**, rounded caps: Lucide or Phosphor (Light). Inline SVG so they inherit `currentColor`.
- Sizes: 16 px (inline with small text), 20 px (buttons), 24 px (nav).
- Core icons: sparkle (AI), calendar, clock, droplet-off (keep dry), moon (don't sleep face-down), brush (cleanse), wind (cool fan dry), phone/WhatsApp, check, x, arrow-left/right, info.
- Icon-only buttons always get an `aria-label`.

### 8.2 Photography

- **Subject:** close-up eye shots of finished sets, natural light, warm skin tones, consistent framing (eye fills ~60% of the frame).
- **Ratios:** lookbook cards **4:5**; hero **3:4** on mobile, **16:9** on desktop; service card thumbnails **1:1**.
- **Treatment:** subtle warm grade; never heavy filters. Rounded corners (`--radius-md`).
- **Source:** Mina's own photos **with her permission**, or clearly-marked placeholder/stock. Don't use images scraped from social media.
- Always set `width`/`height` attributes (prevents layout shift), `loading="lazy"` below the fold, meaningful `alt` ("Hybrid lash set, fluffy, medium length").

### 8.3 Placeholder strategy

If photos aren't ready, use a sand-coloured block with a centered thin-line eye illustration and the style name in display serif. It still looks intentional rather than broken.

---

## 9. Motion

Motion should feel like a soft exhale: short, eased, purposeful.

| Token | Value | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(.2,.8,.2,1)` | entering elements |
| `--ease-in-out` | `cubic-bezier(.4,0,.2,1)` | state changes |
| `--dur-fast` | 120 ms | hover, press |
| `--dur-base` | 220 ms | slot select, chip toggle, toast in |
| `--dur-slow` | 360 ms | sheets/panels opening, page transitions |

**Signature moments**

| Moment | Animation |
|---|---|
| Page change | content fades in + rises 8 px (`--dur-slow`) |
| Slot selected | scale 0.96 → 1 with gold fill sweep (`--dur-base`) |
| **Slot taken by another client** | brief horizontal shake (2 × 4 px), then cross-fade to Booked style (~400 ms total). This is the visual proof of double-booking prevention for judges |
| AI typing | three dots pulsing in sequence |
| Recommendation card | slides up from the chat bottom with a soft blush glow |
| Booking confirmed | check icon stroke draws itself (~600 ms) |
| Hold countdown < 60 s | timer text turns gold-deep; gentle pulse once per 10 s |

**Reduced motion:** under `prefers-reduced-motion: reduce`, replace all movement with instant changes or plain opacity fades, and remove the shake (use a colour/label change only).

---

## 10. Components

Each component lists: anatomy → variants → states → behaviour notes. Class names follow the BEM-style convention in §19.

### 10.1 Button `.btn`

| Variant | Look | Use |
|---|---|---|
| `--primary` | ink fill, cream text, `--radius-md` | one per screen: "Book this", "Confirm booking" |
| `--accent` | gold fill, ink text | on dark sections (hero CTA) |
| `--secondary` | transparent, 1 px ink border | "Compare", "See looks" |
| `--ghost` | text only, gold-deep, underline on hover | "Back", "Change time" |
| `--danger` | danger text/border | "Cancel booking" (dashboard) |

- Heights: 48 px (default), 40 px (`--sm`). Horizontal padding `--space-5`.
- **States:** hover (shadow-2 / slight darken), active (scale .98), focus-visible (3 px gold-bright outline, 2 px offset), disabled (40% opacity, `cursor: not-allowed`), **loading** (label replaced by spinner, keeps width, `aria-busy="true"`).
- Full-width on mobile when inside the sticky action bar.

### 10.2 Service card `.service-card`

```
┌──────────────────────────────┐
│ [ 1:1 photo              ]   │
│ CLASSIC              ♡ (opt) │  ← eyebrow (micro)
│ MM Classic                   │  ← h3
│ Signature natural set        │  ← small, muted
│ GH₵ 280   ·   1 h 30 min     │  ← price (display) · duration (small)
│ ●●○○○ intensity              │
│ [ Book ]   [ Compare ☐ ]     │
└──────────────────────────────┘
```

- Variants: default, `--recommended` (blush ribbon "RECOMMENDED FOR YOU" + gold hairline border), `--compact` (in chat, no photo row).
- Intensity shown as 5 small dots (filled = gold), with text alternative "Intensity 2 of 5".
- Whole card is not one link (it has two actions); the title links to the service detail.

### 10.3 Look card `.look-card`

4:5 image, caption overlay at bottom on an ink→transparent gradient: style name (display) + "See this set →". Tap opens a lightbox/sheet with the photo and a "Book this look" button.

### 10.4 Filter chips `.chip`

Pill, sand fill, ink text, 36 px tall. Selected: ink fill, cream text, check icon. Horizontally scrollable row on mobile with fade edges. Uses `aria-pressed`.

### 10.5 Compare drawer `.compare`

- Collapsed: bottom bar "Compare (2) ↑" appears once ≥ 1 service ticked (max 3).
- Expanded: table with columns per service; rows: Photo, Price, Duration, Intensity, Best for, Upkeep, Refill every. Highlight the row values that differ most. Each column ends with a "Book" button.
- On mobile, columns become swipeable cards side-by-side (scroll-snap).

### 10.6 Date strip `.date-strip`

Horizontal scroll of 14 day pills: weekday (micro) over day number (h3). States: default, selected (ink fill), no openings (muted + "Full" micro-label), closed (hidden or dashed "Closed"). Arrow buttons on md+.

### 10.7 Time slot `.slot`

- 44 × 72 px minimum, `--radius-sm`, tabular time label.
- States as in §4.4; booked slots also carry the micro label "BOOKED" below the time.
- `aria-label="10:00, available"` / `"10:15, booked"`; selected uses `aria-pressed="true"`.

### 10.8 Hold timer `.hold-timer`

Pill in the sticky bar: clock icon + "Held for you · 4:52". Under 60 s → gold-deep + pulse. Expiry → swaps to a toast and the slot returns to available. Announced politely to screen readers only at 1:00 and at expiry (not every second).

### 10.9 Form field `.field`

- Label above input (never placeholder-only). 48 px inputs, sand fill, 1 px line border; focus = ink border + gold-bright ring.
- Helper text below in small/muted; error text in danger with an icon, linked via `aria-describedby`.
- Phone field: prefix "+233" visually attached; `inputmode="tel"`, `autocomplete="tel"`.
- Validate on blur, not on every keystroke.

### 10.10 Policy checklist `.policy`

Collapsible "Before you book" card: deposit, 24 h changes, late fees, refill rule, guests. Required checkbox: "I've read and agree to the studio policies." Key facts are shown, not hidden behind a link.

### 10.11 Toast `.toast`

Top on desktop, bottom (above sticky bar) on mobile. Ink background, cream text, optional action button (gold-deep on ink isn't enough contrast, so use gold-bright). Auto-dismiss after 5 s unless it has an action. `role="status"`.

### 10.12 Modal / Sheet `.sheet`

Bottom sheet on mobile (drag handle, `--radius-lg` top corners), centered modal on lg. Ink overlay at 50%. Focus is trapped inside; Esc closes; focus returns to the trigger.

### 10.13 Chat panel `.chat` (details in §12)

Launcher: 56 px circular ink button with gold sparkle icon, bottom-right, above the sticky bar. Label tooltip on desktop "Ask Mina's AI".

### 10.14 Booking summary `.summary`

Card with service thumbnail, name, date, time range **(start–end)**, price, deposit (50%) line, "Change" ghost links per row. Sticky on lg.

### 10.15 Status badge `.badge` (dashboard)

Micro text in a pill: Confirmed (success on 12% success tint), Pending (gold-deep on blush), Completed (ink on sand), Cancelled (danger, struck), No-show (danger fill, cream text).

---

## 11. Screens

Wireframes are mobile (360 px) unless noted. Section numbers match the journey: 01 Discover · 02 Choose · 03 Book · 04 Return.

### 11.1 Global navigation

```
┌──────────────────────────────────────┐
│ Mina Minks                    ☰      │  ← ink bar, cream wordmark
└──────────────────────────────────────┘
Menu sheet: Looks · Services · Ask the AI · My booking · Aftercare · Contact
```
- lg: inline links + primary "Book now" button at right.
- Footer (ink): contact (WhatsApp, phone, email), studio hours, policies link, "Sample prototype: services and prices to be confirmed with Mina."

### 11.2 Home `/` (01 Discover)

```
┌──────────────────────────────────────┐
│  [ hero photo, 3:4, ink overlay ]    │
│  LASH ARTISTRY · ACCRA               │  eyebrow, gold
│  Luxury should feel personal.        │  display, cream
│  Find the set that suits your eyes,  │
│  then book in under two minutes.     │
│  [ ✨ Find my look ]  (accent)       │  → opens AI consultant
│  [ See the looks ]   (secondary/light)│
├──────────────────────────────────────┤
│  How it works                         │  h2
│  ① Explore looks  ② Get a match  ③ Book │  3 icon steps
├──────────────────────────────────────┤
│  Popular sets   (horizontal cards)    │
├──────────────────────────────────────┤
│  Returning? [ Book your refill → ]    │  sand band
├──────────────────────────────────────┤
│  Footer                               │
└──────────────────────────────────────┘
```
**Goal:** two clear doors in (AI or browse) plus a fast lane for returning clients.

### 11.3 Lookbook `/#/looks` (01 Discover)

- Title "Find your look" + chips: All · Classic · Hybrid · Wet · Volume · Mega.
- 2-column masonry-ish grid of look cards on mobile (3 on md, 4 on lg).
- Empty filter result: "No photos for this style yet. Ask the AI what it looks like."
- Persistent small banner after 6 photos: "Not sure? Let the AI match you ✨".

### 11.4 Services and Compare `/#/services` (02 Choose)

- Eyebrow + title "The menu" + subtitle "Or let the AI pick for you →".
- Grouped sections: **Full sets** · **Refills** · **Other** (removal, consultation).
- Service cards in a 1-col (sm) / 2-col (md) / 3-col (lg) grid.
- Compare drawer as in §10.5.
- Service detail (sheet or route `/#/services/:slug`): large photo carousel (looks for that set), description, "Best for", "Upkeep", "Refill every 2–3 weeks", price/duration, sticky "Book this".

### 11.5 AI consultant `/#/consult` (02 Choose)

See §12 for flow and visuals. Full-screen on sm; 420 px side panel on lg (rest of page stays visible and usable).

### 11.6 Timetable `/#/book/:service` (03 Book)

```
┌──────────────────────────────────────┐
│ ← Back           Step 1 of 2         │
│ Choose a time                         │  h1
│ Hybrid · 1 h 45 min · GH₵ 350 [Change]│
├──────────────────────────────────────┤
│ ◀ [Tue 2][Wed 3][Thu 4][Fri 5] ▶     │  date strip
├──────────────────────────────────────┤
│ MORNING                               │
│ [09:00][09:15][~~09:30~~][~~09:45~~] │
│        BOOKED  BOOKED                 │
│ AFTERNOON                             │
│ [12:00][12:15][12:30] …               │
│ ● Available ● Booked ● Yours          │  legend
├──────────────────────────────────────┤
│ Wed 3 Dec · 10:00–11:45   ⏱ 4:52     │  sticky bar
│ [        Continue        ]            │
└──────────────────────────────────────┘
```
- Showing the **end time** in the sticky bar explains why overlapping times are blocked.
- lg: split view with the booking summary card on the right.

### 11.7 Details `/#/book/details` (03 Book)

```
│ ← Back          Step 2 of 2          │
│ Your details                          │
│ Name  [                 ]             │
│ Phone [+233 |           ]             │
│ Email (optional) [      ]             │
│ Anything Mina should know? [textarea] │  "first set, sensitive eyes…"
│ ▸ Before you book (policies)          │
│ ☐ I agree to the studio policies      │
│ Deposit (50%)  GH₵ 175  · simulated   │
│ [ Confirm booking ]                   │  sticky
```
- Hold timer stays visible here.
- The deposit row is clearly labelled "Simulated for this prototype". Never fake a real payment UI.

### 11.8 Confirmation `/#/booking/:ref` (03 Book)

```
│        ✓ (animated)                   │
│   You're booked, Ama.                 │  h1
│   Reference  MM-7K3Q                  │  tabular, copy button
│ ┌ summary card ─────────────────────┐ │
│ │ Hybrid · Wed 3 Dec · 10:00–11:45  │ │
│ │ Mina Minks Studio, Accra  [Map]   │ │
│ │ Deposit paid GH₵ 175 (simulated)  │ │
│ └───────────────────────────────────┘ │
│ [ Add to calendar ] [ WhatsApp Mina ] │
│ Before your visit                     │
│ · Arrive with clean, makeup-free eyes │
│ · Up to 10 min late = GH₵ 30 fee      │
│ · Changes allowed until Tue 2 Dec 10:00│
│ [ Back to home ]                      │
```
The "Before your visit" tips are sample content; confirm them with Mina.

### 11.9 Aftercare `/#/aftercare/:ref` (04 Return)

```
│ YOUR HYBRID SET · 3 DEC               │  eyebrow
│ Keep them beautiful                   │  h1
│ ┌ blush card ───────────────────────┐ │
│ │ 💧 Keep dry until Fri 5 Dec, 11:45 │ │  computed, emphasised
│ └───────────────────────────────────┘ │
│ ☐ Don't touch with unclean hands      │  icon checklist
│ ☐ Avoid sleeping face-down            │  (ticking is just for her,
│ ☐ Cleanse every 24–48 h, fan-dry      │   saved locally)
│ ☐ No oil-based products near eyes     │
│ Your refill window                    │
│ [====●=========]  17 – 24 Dec          │  progress bar from appt → window
│ [ Book your refill ]                  │
│ Aftercare kit · GH₵ 130  (sample)     │
```

### 11.10 My booking lookup `/#/my-booking`

Reference + phone fields → shows confirmation view with "Change time" (if > 24 h away) and "Cancel" (with a policy reminder that the deposit is non-refundable).

---

## 12. The AI Consultant: Conversation Design

### 12.1 Visual anatomy

```
┌ ink header ───────────────────────────┐
│ ✨ Mina's lash consultant      ✕      │
│ AI assistant · answers from Mina's menu│  muted-on-dark
├───────────────────────────────────────┤
│ (AI bubble, blush, left)              │
│ Hi! I'll help you find a set that      │
│ suits you. Is this your first time? ✨ │
│ [First set] [Had lashes before] [Refill]│ quick replies (pills)
│                     (user bubble, ink,│
│                      cream text, right)│
│ (AI) …typing ● ● ●                     │
│ ┌ service-card--recommended --compact ┐│
│ │ MM Classic · GH₵ 280 · 1 h 30 min   ││
│ │ "Natural, low upkeep, signature"    ││
│ │ [Book this] [See looks] [Compare]   ││
│ └─────────────────────────────────────┘│
├───────────────────────────────────────┤
│ [ Type a question…            ] [ ➤ ] │
└───────────────────────────────────────┘
```

- AI bubbles: blush, ink text, `--radius-lg` with the bottom-left corner at `--radius-sm`.
- User bubbles: ink, cream text, bottom-right corner at `--radius-sm`.
- Max bubble width 80%. Timestamps hidden (not useful here).
- The header states plainly that it's an AI. Don't pretend it's Mina herself.

### 12.2 Conversation flow

```
Greeting
  └─► Q1 Experience: First set / Had lashes before / Here for a refill
        ├─ Refill ─► "Which set do you have?" ─► Refill recommendation ─► Book
        └─► Q2 Look: Natural / Fuller but wearable / Dramatic / Textured / Show me
              └─► Q3 Occasion: Everyday / Event / Holiday
                    └─► Q4 Upkeep: Low / Medium / High   (skippable)
                          └─► Recommendation + 1 alternative
                                ├─ Book this ─► Timetable (service preselected)
                                ├─ See looks ─► Lookbook filtered
                                ├─ Compare   ─► Compare drawer with both
                                └─ "Something else?" ─► free text
```

- **Max 4 questions before a recommendation.** Show progress subtly: "2 of 4" in micro text under quick replies.
- Free text is always allowed. If she types instead of tapping, the AI still follows the flow.

### 12.3 Behaviour rules (visible to the user as tone)

| Situation | AI response pattern |
|---|---|
| Asks price/duration | Answer from menu, offer "Book" or "Compare" chip |
| Asks "is Wednesday free?" | "I can't see the diary, but the timetable shows live openings." + [Open timetable] |
| Mentions allergy/irritation/eye condition | Kind, clear: can't advise medically; suggest a consultation with Mina + [WhatsApp Mina] |
| Off-topic | One light sentence, steer back: "I'm best at lashes. Want help choosing a set?" |
| Unsure between two | Offer the compare view with both |
| Offline fallback active | Header shows "Quick-match mode" pill; the quick-reply flow still works |

### 12.4 Chat states

- **Empty/first open:** greeting + 3 starter chips (First set · Refill · Just browsing).
- **Loading:** typing dots; input disabled; send button shows spinner.
- **Error:** inline system line (muted, centered): "I lost connection for a moment. Try again?" [Retry].
- **Long conversation:** auto-scroll to newest only if she's already near the bottom; otherwise show a "↓ New message" pill.

---

## 13. Timetable: The Double-Booking UX

This is the judged feature, so the design must make prevention **obvious**.

### 13.1 Visible principles

1. **Booked times stay on the grid** (greyed, struck, labelled). Hiding them makes the studio look empty and hides the proof.
2. **Duration is visible.** When she hovers/focuses a slot (lg) or selects it (sm), show a light gold "ghost band" across all the 15-min slots it will occupy. She sees *why* a 10:15 slot is blocked by a 10:00 booking.
3. **Live changes are animated** (§9): a remote booking makes slots shake once and turn Booked.
4. **Every rejection offers a way forward:** nearest 3 alternative times as chips inside the message.

### 13.2 Interaction states

| Situation | What she sees |
|---|---|
| Taps available slot | Slot turns gold; ghost band covers its duration; sticky bar shows `10:00–11:45` + hold timer |
| Taps a booked slot | Nothing selectable (disabled). On focus, screen reader reads "10:15, booked" |
| Another client takes her *selected but not yet held* slot | Shake + toast: "10:00 was just booked by someone else. Try 10:30, 11:15 or 13:00." (chips) |
| Server says 409 on confirm | Sheet: "So close! That time was taken a moment ago." + 3 alternatives + "Pick another time" |
| Hold expires | Toast: "Your hold on 10:00 has ended. It may still be free." Slot rechecked automatically |
| Day fully booked | Day pill shows "Full"; grid shows a calm empty state: "Wednesday is fully booked. Thursday has 6 openings →" |
| Studio closed | "Mina's studio is closed on Mondays." + next open day button |

### 13.3 Demo affordance (prototype only)

Add a discreet "Demo" link in the footer that opens a second-client view (or simply open two tabs). Optional: a tiny badge in the corner of each tab, "Client A" / "Client B" (from a `?as=` URL param), so judges can tell the windows apart.

---

## 14. Mina's Dashboard

Practical over pretty, but still on-brand (same tokens, more density).

### 14.1 Layout (lg-first; usable on mobile)

```
┌ ink sidebar ┐┌───────────────────────────────────────────────┐
│ Mina Minks  ││ Wednesday, 3 Dec        ◀ Today ▶   [+ Block time]│
│ Today       │├───────────────────────────────────────────────┤
│ Week        ││ 3 bookings · GH₵ 1,080 expected · 1 refill due │  stat strip
│ Clients     │├───────────┬───────────────────────────────────┤
│ Services    ││ 09:00     │                                   │
│ Settings    ││ 10:00     │ ┌ Hybrid · Ama K. · Confirmed ┐   │  block height = duration
│             ││ 11:00     │ │ 10:00–11:45   first set      │   │
│             ││           │ └▒▒ buffer ▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒┘   │  hatched buffer
│             ││ 12:00     │                                   │
│             ││ 13:00     │ ┌ Lunch (blocked) ─────────────┐  │  dashed
└─────────────┘└───────────┴───────────────────────────────────┘
```

- Mobile: sidebar becomes a bottom tab bar; timeline becomes a list of cards in time order.
- Booking block colour = service category tint (light blush/sand variants) + status badge.
- Tap a block → right-hand drawer: client, phone (tap to call/WhatsApp), notes, deposit, history; actions: **Mark completed** · **Reschedule** · **No-show** · **Cancel** (danger, with confirm dialog).
- **Reschedule** opens the same timetable component in "provider mode" (shows client name on booked slots).

### 14.2 Feedback

Every action gives a toast with **Undo** for 5 s (except confirmed cancellations). "Completed" also shows "Aftercare link ready → Copy / Send via WhatsApp".

---

## 15. States: Empty, Loading, Error, Offline

| Area | Loading | Empty | Error |
|---|---|---|---|
| Lookbook | sand skeleton cards with shimmer (no shimmer under reduced motion) | "No photos for this style yet." + AI CTA | "Photos didn't load." [Retry] |
| Services | 3 skeleton cards | (shouldn't happen) "The menu is being updated. Message Mina." | [Retry] |
| Timetable | skeleton slot grid (correct count of placeholders) | "Fully booked" / "Closed" patterns (§13.2) | "We couldn't load times." [Retry] + WhatsApp fallback |
| Chat | typing dots | greeting + starters | inline retry line |
| Confirmation | full-screen spinner with "Confirming your booking…" (never leave her guessing) | n/a | Specific: taken (409) / expired (410) / generic with retry |
| Dashboard | skeleton timeline | "No bookings today. Enjoy the breather." | banner with retry |

**Offline banner** (on `offline` event): thin ink bar at top: "You're offline. We'll reconnect automatically." Disable Confirm buttons while offline.

**Skeleton rule:** match the real layout's shape and size, so content doesn't jump in.

---

## 16. UX Copy Library

Keep all strings in one JS module (e.g. `copy.js`) so tone stays consistent and edits are easy.

| Key | Copy |
|---|---|
| `hero.title` | Luxury should feel personal. |
| `hero.sub` | Find the set that suits your eyes, then book in under two minutes. |
| `cta.findLook` | Find my look |
| `cta.seeLooks` | See the looks |
| `cta.bookThis` | Book this |
| `cta.continue` | Continue |
| `cta.confirm` | Confirm booking |
| `cta.refill` | Book your refill |
| `timetable.title` | Choose a time |
| `slot.booked` | Booked |
| `hold.active` | Held for you · {mm:ss} |
| `hold.expired` | Your hold on {time} has ended. It may still be free. |
| `conflict.toast` | {time} was just booked by someone else. Try one of these: |
| `conflict.sheet.title` | So close! That time was taken a moment ago. |
| `day.full` | {day} is fully booked. {nextDay} has {n} openings. |
| `day.closed` | The studio is closed on {weekday}s. |
| `form.name.error` | Please add your name so Mina knows who's coming. |
| `form.phone.error` | That number doesn't look right. Try 024 123 4567 or +233 24 123 4567. |
| `form.policy.error` | Please agree to the studio policies to continue. |
| `deposit.note` | 50% deposit (simulated for this prototype) |
| `confirm.title` | You're booked, {firstName}. |
| `aftercare.keepDry` | Keep dry until {date}, {time} |
| `aftercare.window` | Your refill window: {start} – {end} |
| `aftercare.late` | It's been over 3 weeks, so you might need a full set. Ask the AI or Mina. |
| `chat.greeting` | Hi! I'll help you find a set that suits you. Is this your first time? ✨ |
| `chat.medical` | I can't give advice on eye health or allergies. Mina can talk it through with you before your appointment. |
| `chat.noDiary` | I can't see the diary, but the timetable shows live openings. |
| `chat.offline` | Quick-match mode |
| `error.generic` | Something went wrong on our side. Please try again. |
| `offline.banner` | You're offline. We'll reconnect automatically. |
| `footer.sample` | Sample prototype: services, prices and policies to be confirmed with Mina. |

---

## 17. Accessibility

Target: **WCAG 2.1 AA**.

| Area | Requirement |
|---|---|
| Contrast | Use only the verified pairs in §4.2 for text |
| Focus | `:focus-visible` ring: 3 px `--color-gold-bright` (on dark) or ink (on light), 2 px offset. Never `outline: none` without a replacement |
| Keyboard | Whole booking path doable with Tab/Shift-Tab/Enter/Space; date strip & slot grid support arrow keys (roving `tabindex`) as a bonus |
| Semantics | One `<h1>` per view; landmarks `<header> <nav> <main> <footer>`; slots are `<button>`; forms use `<label for>` |
| Live regions | Chat log `aria-live="polite"`; toasts `role="status"`; errors `role="alert"` |
| Route changes | On hash change, move focus to the new view's `<h1>` (with `tabindex="-1"`) and update `document.title` |
| Images | Meaningful `alt`; decorative images `alt=""` |
| Motion | Honour `prefers-reduced-motion` (§9) |
| Touch | Targets ≥ 44 × 44 px; 8 px min spacing between slots |
| Colour independence | Booked = colour **+** strikethrough **+** "Booked" label |
| Time limits | Hold timer is announced at 1:00 left; offer "Need more time?" button to extend once (WCAG 2.2.1) |
| Zoom | Layout works at 200% zoom and 320 px width without horizontal scroll |

---

## 18. Responsive Behaviour

| Element | sm (< 640) | md (640–1023) | lg (≥ 1024) |
|---|---|---|---|
| Nav | wordmark + menu sheet | same | inline links + Book now |
| Hero | 3:4 photo, text overlaid | 1:1 photo | split: text left, photo right (16:9) |
| Look grid | 2 cols | 3 cols | 4 cols |
| Service grid | 1 col | 2 cols | 3 cols |
| Compare | swipeable cards | table (2–3 cols) | table |
| Chat | full-screen sheet | full-screen sheet | 420 px right panel |
| Timetable | stacked; sticky bottom bar | stacked; sticky bar | split view with sticky summary |
| Slot grid | 4 per row | 6 per row | 6–8 per row |
| Dashboard | list + bottom tabs | list + bottom tabs | sidebar + timeline |

Test widths: **360, 390, 768, 1024, 1280, 1440**.

---

## 19. CSS Architecture and Naming

### 19.1 File layering (load in this order)

1. `tokens.css`: only custom properties (colours, type, space, radius, shadow, motion), in `:root`.
2. `base.css`: reset, element defaults (`body`, headings, links, `:focus-visible`), font-face.
3. `layout.css`: `.container`, `.stack`, `.grid`, `.split`, `.sticky-bar`.
4. `components.css`: one section per component in §10.
5. `utilities.css`: small helpers (`.visually-hidden`, `.text-muted`, `.tabular`).
6. `dashboard.css`: provider-only styles.

### 19.2 Naming convention (BEM-style)

- Block: `.slot` · Element: `.slot__time`, `.slot__label` · Modifier: `.slot--booked`, `.slot--selected`.
- **State from JS via attributes**, not ad-hoc classes, where an ARIA attribute already exists: style `.slot[aria-pressed="true"]` and `.slot:disabled`. Your JS then only toggles meaningful attributes, and accessibility and styling stay in sync.
- Use `data-*` for JS hooks (`data-start="600"`), classes for styling only.

### 19.3 Token discipline

- Components reference **tokens only**. No raw hex values outside `tokens.css`.
- If you need a new value twice, it becomes a token.
- The dashboard can define a few density overrides (e.g. smaller `--space-*`) scoped to `.studio`.

> Note: this palette updates `IMPLEMENTATION.md` §13.1. `--muted` is `#6b625d` (the earlier `#7a716c` failed contrast on cream), and gold is not used for text on light backgrounds.

---

## 20. Design QA Checklist

Run before the demo:

**Visual**
- [ ] Only token colours used; gold never used as text on cream
- [ ] Headings use the display serif; UI uses DM Sans; no third font
- [ ] Prices/times use tabular numbers and align
- [ ] Images have consistent ratios, warm grade, no layout shift
- [ ] One primary button per screen

**Journey**
- [ ] Home → AI → recommendation → Book this → timetable preselected
- [ ] Booked slots visible, struck, labelled; duration ghost band works
- [ ] Remote booking animation fires in the second tab
- [ ] Conflict messages always include alternatives
- [ ] Confirmation shows reference, start–end time, policies
- [ ] Aftercare shows computed keep-dry deadline and refill window
- [ ] Dashboard: complete → aftercare link; reschedule respects overlaps

**Quality**
- [ ] Every state in §15 designed (no blank screens)
- [ ] Copy matches §16 voice; no raw error codes shown
- [ ] Keyboard-only booking works; focus visible everywhere
- [ ] `prefers-reduced-motion` respected
- [ ] Tested at 360 / 768 / 1280 px
- [ ] Footer "sample prototype" disclaimer present

---

*Design spec for the Mina Minks hackathon prototype. Brand cues drawn from minaminks.com; all photos, services, prices and policies to be confirmed with Mina before launch.*
