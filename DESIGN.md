---
name: Watchlist
description: Personal price-watching desk styled as independent game-shop shelf-edge price labels.
colors:
  shelf-ink: "#111813"
  shelf-raised: "#1b251f"
  shelf-line: "#35463b"
  shelf-text: "#f2f5ec"
  shelf-muted: "#a9b6ab"
  paper-ground: "#e9ece5"
  rail-ground: "#f4f5ef"
  label-paper: "#fdfdf8"
  label-paper-alt: "#f4f6ef"
  ink: "#0f1411"
  ink-secondary: "#2a352d"
  muted: "#56625a"
  hairline: "#c5cbc0"
  hairline-soft: "#dfe3d9"
  flag: "#d9ff43"
  flag-ink: "#11170c"
  flag-wash: "#f1f9cf"
  flag-hover: "#c9ee35"
  alert: "#cf3e22"
  alert-wash: "#fcedea"
  alert-ink: "#982812"
  good: "#17653f"
  good-wash: "#e4f4e9"
  info: "#2a5365"
  info-wash: "#e8f0f4"
  focus: "#0b6f6b"
  dark-ground: "#0c120e"
  dark-rail: "#111914"
  dark-paper: "#18211b"
  dark-paper-alt: "#131b16"
  dark-ink: "#f0f4ec"
  dark-ink-secondary: "#cbd5cb"
  dark-muted: "#9eae9f"
  dark-hairline: "#334137"
  dark-hairline-soft: "#27332b"
  dark-flag-wash: "#25311a"
  dark-alert: "#ff6a4d"
  dark-alert-wash: "#331812"
  dark-alert-ink: "#ffb3a3"
  dark-good: "#8ee39f"
  dark-good-wash: "#12301f"
  dark-info: "#9cc9dd"
  dark-info-wash: "#132631"
typography:
  display-price:
    fontFamily: "Barlow Semi Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "36px"
    fontWeight: 800
    lineHeight: 0.95
    letterSpacing: "-0.01em"
  list-headline:
    fontFamily: "Barlow Semi Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "0.025em"
  card-title:
    fontFamily: "Barlow Semi Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "0.005em"
  body:
    fontFamily: "Barlow, ui-sans-serif, system-ui, -apple-system, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
  meta:
    fontFamily: "Barlow, ui-sans-serif, system-ui, -apple-system, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontFamily: "Barlow Semi Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.1em"
  label-body:
    fontFamily: "Barlow, ui-sans-serif, system-ui, -apple-system, sans-serif"
    fontSize: "11px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.06em"
rounded:
  tag: "2px"
  control: "3px"
  notice: "4px"
  card: "5px"
spacing:
  tight: "4px"
  compact: "8px"
  base: "12px"
  roomy: "16px"
  section: "22px"
  page: "26px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.label-paper}"
    typography: "{typography.label-body}"
    rounded: "{rounded.control}"
    padding: "7px 12px"
    height: "34px"
  button-primary-hover:
    backgroundColor: "#263229"
  button-flag:
    backgroundColor: "{colors.flag}"
    textColor: "{colors.flag-ink}"
    typography: "{typography.label-body}"
    rounded: "{rounded.control}"
    padding: "7px 12px"
    height: "34px"
  button-flag-hover:
    backgroundColor: "{colors.flag-hover}"
  button-header:
    backgroundColor: "{colors.shelf-ink}"
    textColor: "{colors.shelf-text}"
    typography: "{typography.label-body}"
    rounded: "{rounded.control}"
    padding: "7px 12px"
    height: "34px"
  button-header-hover:
    backgroundColor: "{colors.shelf-raised}"
  watch-strip:
    backgroundColor: "{colors.label-paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
  price-label:
    backgroundColor: "{colors.label-paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "10px 14px 10px 16px"
  chip-target-hit:
    backgroundColor: "{colors.flag}"
    textColor: "{colors.flag-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "3px 6px 2px"
  chip-source:
    backgroundColor: "{colors.hairline-soft}"
    textColor: "{colors.ink-secondary}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "3px 6px 2px"
  field-input:
    backgroundColor: "{colors.label-paper-alt}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "8px 10px"
    height: "36px"
  rail-filter-active:
    backgroundColor: "{colors.shelf-ink}"
    textColor: "{colors.shelf-text}"
    rounded: "{rounded.control}"
    padding: "8px 9px"
  buy-button:
    backgroundColor: "{colors.ink}"
    textColor: "#ffffff"
    typography: "{typography.label-body}"
    rounded: "{rounded.control}"
    padding: "7px 10px"
    height: "32px"
---

# Design System: Watchlist

## Overview
**Creative North Star: "The Shelf-Edge Price Desk"**

The interface borrows the visual language of independent game-shop shelf-edge labels: a deep shelf-green header, warm white label stock on a cool paper-grey field, condensed price numerals, and fluorescent chartreuse flags for the two states that matter, target hit and local match. It is a working tool first; the world enters only through type, palette, density and the shelf-strip signature.

The old neutral cards on grey with a teal accent are the anti-reference. Every element still uses standard web controls: search, status filters, select, buttons, disclosure panels, tables, textarea and progress. Nothing is dressed as a shop shelf in a way that slows the daily scan. Priority order, chartreuse flags and large price labels answer “should I buy now?” before the visitor opens a drawer.

**Key Characteristics:**
- Deep shelf-ink header with a chartreuse baseline over a cool paper-grey desk and warm white label strips.
- Condensed display numerals and tracked condensed labels paired with a workhorse sans; tabular figures everywhere.
- Dense three-column shelf strips that stack to two columns and then a full-width buy row.
- One disclosure per watch holds the offer table, price trail, note and Slickdeals matches.
- Light and dark themes share the same semantic colors and keep the dark shelf header fixed.

## Colors
A committed shelf-green and paper-grey pairing with one fluorescent win color and one signal red for gaps and failures. Light and dark themes share the same semantic roles; the shelf header stays dark in both.

### Shelf & Ground
- **Shelf Ink** (`#111813`): top header, active rail filter, primary button, chart line. Fixed across themes.
- **Shelf Raised** (`#1b251f`): hover field for header controls and active rail rows.
- **Shelf Line** (`#35463b`): header control borders and search field border.
- **Shelf Text** (`#f2f5ec`): text on shelf ink.
- **Shelf Muted** (`#a9b6ab`): brand sublabel and search icon.
- **Paper Ground** (`#e9ece5`; dark `#0c120e`): desk background.
- **Rail Ground** (`#f4f5ef`; dark `#111914`): filter rail, table header, empty-state field.
- **Label Paper** (`#fdfdf8`; dark `#18211b`): watch strips and add panel.
- **Label Paper Alt** (`#f4f6ef`; dark `#131b16`): inputs, textarea, chart field.

### Ink & Lines
- **Ink** (`#0f1411`; dark `#f0f4ec`): primary text and light-theme primary button.
- **Ink Secondary** (`#2a352d`; dark `#cbd5cb`): rail labels, panel titles, note previews.
- **Muted** (`#56625a`; dark `#9eae9f`): metadata, placeholders, collapsed summaries.
- **Hairline** (`#c5cbc0`; dark `#334137`): card borders, input borders, strong dividers.
- **Hairline Soft** (`#dfe3d9`; dark `#27332b`): internal dividers, drawer rules, source chips.

### Signals
- **Flag Chartreuse** (`#d9ff43`): target-hit and local-match chips, flag button, active filter count, dark-theme buy button, chart baseline.
- **Flag Ink** (`#11170c`): text and icons on chartreuse.
- **Flag Wash** (`#f1f9cf`; dark `#25311a`): local-store row highlight in the offers table.
- **Signal Red** (`#cf3e22`; dark `#ff6a4d`): unsatisfied target gaps, check-failed chip, remove hover. Dark alert wash is `#331812` with text `#ffb3a3`.
- **Good Green** (`#17653f`; dark `#8ee39f`): best-offer row, price-drop deltas, success flash. Wash is `#e4f4e9` light and `#12301f` dark.
- **Info Blue** (`#2a5365`; dark `#9cc9dd`): local-store price shown above the best price. Wash is `#e8f0f4` light and `#132631` dark.
- **Focus Teal** (`#0b6f6b`): keyboard focus ring in light; dark uses chartreuse `#d9ff43`.

### Named Rules
**The Chartreuse Means Win Rule.** Chartreuse appears only on target-hit and local-match chips, the flag button, active filter count badges, the header baseline and the dark-theme buy button. If it stops meaning “act now”, it stops being used.

**The Dark Shelf Rule.** The top header stays shelf-ink in both themes. Only the desk ground, label stock, borders and ink flip with `prefers-color-scheme`.

**The Gap Is Red Rule.** An unsatisfied target gap uses signal red. Once the price meets the target, the gap switches to good green and reads as under-target.

## Typography
**Display and Labels:** Barlow Semi Condensed 600 and 800, self-hosted WOFF2 with `Barlow, ui-sans-serif, system-ui, sans-serif` fallback. Condensed caps and big numerals carry the shelf-label voice.
**Body:** Barlow 400 and 600, self-hosted WOFF2 with `ui-sans-serif, system-ui, -apple-system, sans-serif` fallback. The root sets `font-variant-numeric: tabular-nums` so prices and totals align.

### Hierarchy
- **Display price** (Barlow Semi Condensed 800, 36px/0.95, -0.01em; cents 19px/700; mobile 31px): price inside the shelf strip. Out-of-stock state drops to 25px/800 muted.
- **List headline** (Barlow Semi Condensed 800, 22px/1, 0.025em, uppercase; mobile 20px): desk heading. Panel titles use 11px/800, 0.13em, uppercase.
- **Card title** (Barlow Semi Condensed 700, 19px/1.15, 0.005em, `text-wrap: balance`; mobile 17.5px): watch title linking to the source page.
- **Body** (Barlow 400, 14px/1.45): base text. Metadata is 12px/1.4; note textarea 13px/1.45; footer 12px.
- **Label** (Barlow Semi Condensed 700, 11px/1, 0.1em, uppercase; body-sans buttons Barlow 700, 11px/1, 0.06em): chips, rail headings, table headers, field labels and buttons. No functional text goes below 11px.

**The Condensed Numeral Rule.** Prices are always Barlow Semi Condensed 800 with tabular numerals; never set prices in the body sans or with proportional figures.

## Layout
The app centers on a 1240px maximum width. Desktop uses a 236px sticky filter rail and a fluid desk; the rail narrows to 208px at 1020px, then the layout stacks at 860px, where the rail becomes a two-row horizontal filter bar. At 560px the header compacts and the add form becomes one column.

- **Shelf strip grid:** desktop `minmax(0, 1fr) 194px 224px` for identity, price label and action column. At 860px it becomes two columns `minmax(0, 1fr) 162px` with the action column spanning below; at 560px the price column is 138px.
- **Desk rhythm:** padding 22px 26px 44px on desktop, 14px 14px 36px under 860px, 12px 10px 30px under 560px. Strips use an 8px gap; cards and panels use a 12/16/22px internal rhythm.
- **Drawer grid:** two columns `minmax(0, 1.35fr) minmax(260px, 1fr)` (offers left; trail, note, deals right). One column below 1020px.
- **Spacing scale:** 4px tight, 8px compact, 12px base, 16px roomy, 22px section, 26px page.
- **Breakpoints:** 1020px, 860px and 560px, plus the OS dark color scheme.

**The Strip First Rule.** The default view is always a scannable shelf strip. Offers, price trail, notes and deals wait inside the disclosure, never in a second always-open card.

## Elevation & Depth
Quiet, lifted paper. Watch strips and the add panel sit one step above the ground with a 1px top highlight and a soft downward shadow. Controls stay flat with borders and tonal hover. There is no glow, no glass blur and no hard offset shadow.

**Shadow Vocabulary**
- **`--shadow` (strip and panel):** `0 1px 0 rgba(15,20,17,.08), 0 12px 24px -20px rgba(15,20,17,.5)`. Dark: `0 1px 0 rgba(0,0,0,.4), 0 16px 28px -22px rgba(0,0,0,.9)`.
- **Header baseline:** 4px solid chartreuse border, no shadow. The header is sticky above the rail and desk.
- **Drawer summary hover:** switches to label-paper-alt with bottom corners at 5px; the open drawer adds no shadow.

**The Dashed Tear Rule.** Dashed rules only mark removable label seams: between product and price, above rail notes and above the footer. Structural row and table dividers use solid hairlines.

## Shapes
Rectilinear price-tag geometry. Chips use 2px corners, buttons, inputs, table frames, empty icons and tables use 3px, notice banners use 4px, and watch strips and the add panel use 5px. Borders are 1px; tags carry a 1px colored or hairline border and fill solid. No large pills; only the progress track and the brand mark round lightly. Icons are authored 24px outline SVGs with 2px round stroke, rendered at 16px, 13px or 11px, and never replaced by emoji or glyph characters.

## Components
### Buttons
- **Primary and flag buttons:** 34px tall, 3px radius, 7px by 12px padding, 11px Barlow 700 uppercase, 0.06em tracking. Primary uses Ink on Label Paper (chartreuse on dark); flag uses Flag on Chartreuse. Hover darkens or lightens the fill; active translates down 1px; disabled drops to 55% opacity with progress cursor; `:focus-visible` shows a 2px focus ring with 2px offset.
- **Header buttons:** 34px tall on Shelf Ink with Shelf Line border and Shelf Text; hover fills Shelf Raised. Under 560px the icons hide to keep Refresh all and Add watch on the brand row.
- **Buy button:** 32px tall, 3px radius, fills the action column; Ink with white text in light, Flag with Flag Ink in dark.
- **Quiet and icon buttons:** quiet text buttons use muted ink with underline on hover; icon buttons are 32px square with a hairline border, turning alert-colored on the remove hover. Small buttons are 29px tall with 11px labels.

### Inputs and Fields
Inputs and textareas use Label Paper Alt, 1px Hairline, 3px radius, 8px by 10px padding; single-line inputs are 36px tall. Focus uses a 2px Focus Teal outline inset by 1px (chartreuse in dark). Placeholders use Muted at full opacity. Fields sit under 11px condensed uppercase labels; optional hints appear in sentence-case 11px Barlow. The target price input uses a leading `$` prefix positioned inside the field.

### Chips and Flags
Chips are 11px Barlow Semi Condensed 700 uppercase, 2px radius, 3px by 6px padding. Source chips use Hairline Soft on Ink Secondary. Target hit and local match use Chartreuse on Flag Ink. A local store above the best price uses Info wash and Info text. Slickdeals and low-price tags use a transparent field with a Hairline border. Check failure uses Signal Red with white text.

### Rail Navigation
The filter rail uses 8px by 9px rows with 3px radius and a right-aligned condensed count badge. Inactive rows are flat with Ink Secondary; hover uses Label Paper Alt; active rows fill Shelf Ink with Shelf Text and turn the count badge chartreuse. Under 860px rows become horizontally scrollable chips with hairline borders and the sort select occupies the right column.

### Signature Component: Shelf Strip
A 5px radius Label Paper strip with a soft shadow and 1px Hairline border. Desktop columns: identity, dashed-seam price label, action column separated by a solid Hairline Soft rule. Identity holds chips, a balanced condensed title, 12px metadata and an optional two-line note preview. The price label stacks an 11px tracked kicker, the 36px condensed price and a 12px best-store line. The action column holds the target line, an inline Edit target disclosure, the Buy button and square check/remove icon buttons. An error note with a full alert border sits under the main grid; a disclosure summary strip forms the footer, with a chevron rotating 180 degrees when open. Hover deepens only the border.

### Inline Target Editor and Note
Edit target is a native disclosure; opening it focuses and selects the numeric input. The inline form is 92px input plus a 29px Save button, posting to `/target/<id>`. Notes are a resizable 76px textarea with an 11.5px character counter (`n / 1000`) and a 29px Save note button. Save buttons show a disabled busy label while submitting.

### Watch Drawer, Offers Table, Price Trail
The drawer body sits on Label Paper with a top Hairline Soft rule and opens with an short 0.18s fade and 4px rise. The offers table has a sticky rail-colored header, 1px soft row rules, right-aligned tabular prices and a scroll region capped at 330px. Best in-stock rows use a Good wash and Good price; local rows use Flag Wash. Price trail uses an inline SVG step line (320x74 viewBox) on Label Paper Alt with Good wash area fill, 1.8px Ink stroke and a chartreuse end dot; the latest six points list below with green drop deltas and red rise deltas. Empty trail uses a dashed hairline box.

### Feedback and Empty States
Flash banners are 4px-radius full-bordered notices: Good border and wash for success, Alert border and wash for errors, with a right-aligned Undo button in the success banner. Refresh-all progress uses a native `<progress>` bar with an Ink accent plus live count text. Empty states use a dashed Hairline field on Rail Ground, a 42px icon tile and a flag action. The add panel is a Label Paper card above the list, closed by default and opened by the header flag button.

## Do's and Don'ts
### Do:
- Do keep the header shelf-ink with its 4px chartreuse baseline in both themes.
- Do reserve chartreuse for target-hit, local-match, flag actions and active counts.
- Do set every price in Barlow Semi Condensed 800 with tabular numerals.
- Do use 1px hairline borders and the 2px/3px/4px/5px radius scale.
- Do show the target gap and local-store state on every strip where they exist.
- Do use authored 24px outline SVG icons with 2px stroke, scaled to 16px, 13px or 11px.
- Do keep labels and functional text at 11px or larger.

### Don't:
- Don't use chartreuse as decoration or for non-winning states.
- Don't add gradients, glass blur, hard offset shadows, or a colored accent stroke down one side of a box.
- Don't turn strips, chips or notices into large pills; only progress uses a rounded track.
- Don't introduce another type family or set prices in Barlow body sans.
- Don't use emoji or Unicode glyphs as icons.
- Don't make a second always-open detail panel or nested cards inside a strip.
- Don't reorder the strip so the price loses its place before the buy action.
