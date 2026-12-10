# Full Court Buckets: repository working instructions

## Current owner-required portrait source and style standard (2026-09-28)

The owner approved the latest realistic Aaliyah Nye illustration and instructed ChatGPT to find the real source photograph next time, own source selection and quality review, and ALWAYS use the uploaded Cameron Brink example to remember how every illustration should look. This section supersedes conflicting older portrait-art instructions below. It does not restart autonomous publishing, change existing task schedules, or change the current owner/Cursor publication arrangement.

### Mandatory style reference, every time

Use the actual owner-supplied `Cameron Brink EXAMPLE.png` as the visual STYLE reference before every new player illustration, not just a remembered written description. This specific example controls realism, subtle illustrated finish, natural skin texture, lighting, edge treatment, framing, head/shoulder scale and white jersey with black trim. Do not use the previous rejected cartoon/vector versions or substitute a different Cameron image.

Exact reference identification:
- Conversation attachment: `file_00000000c17081fd8f8c652cab2353b8`.
- Original filename: `Cameron Brink EXAMPLE.png`.
- SHA-256: `3d1710770d628376ef4119d8965b26c34ec91c600061cea66fdb3c49b11409c5`.
- Original bytes: 2,301,344; PNG, 1254 x 1254, RGBA, alpha extrema 0-255, decoded and hashed on 2026-09-28.
- The attachment was mounted at `/mnt/data/Cameron Brink EXAMPLE.png` for this instruction update. This is a session path, not a permanent Drive or repository asset. A Drive upload attempt returned a file-reference validation error; no durable Drive image copy was established in this update. Do not invent one or describe a different existing Cameron draft as this example. Retrieve the exact attachment or another verified copy with the same hash when required.

Cameron's example is for STYLE ONLY. Never transfer her face, complexion, eye color, hair or facial proportions onto another player.

### Source, generate, review

1. Find ONE clear real photograph of the requested player before generating, without making the owner find it. Prefer a photo attached to a named official WNBA/team/college player profile. Use a user-supplied real photo as the primary source when provided. Confirm the source's caption/player name and official profile ID; do not guess an unknown person's identity from pixels. Save the actual source URL/reference and inspect the photo, not just its search snippet.
2. Use that player's real photo for likeness and the exact Cameron example for visual style. Additional official photographs may clarify source attribution or visible details, but do not average unrelated faces or delay a clear one-photo task by rebuilding the publication pipeline. One real-photo source replaces the earlier name-only/generic-face generation process.
3. Generate one player, head and shoulders/upper chest, with realistic proportions and faithful visible features from the source. Preserve complexion, facial structure and hairstyle rather than inventing generic glamour features. Use natural lighting and subtle realistic illustration, NOT heavy comic outlines, flat vector shading or exaggerated/cartoon anatomy.
4. Keep the standardized plain white basketball top with black trim, genuine transparent background and high-resolution original PNG. No names, text, team/sponsor/league logos, numbers, scenery, halos or poster graphics inside the image. Remove logos from any retained headband. No added jewelry; follow the established no-jewelry standard unless the owner requests otherwise. Keep a little space above the hair and the same compact shoulder crop as the example. Never stretch, upscale a thumbnail or reduce quality for transport.
5. Check source attribution against the official WNBA/team profile, then review the output's visible features against the actual source and its rendering/framing against the Cameron example. These are separate source-provenance and visual-quality checks, NOT facial recognition or proof of identity. Do not claim that reference photos were inspected or a check passed unless it actually occurred. Reject obvious departures instead of presenting a generic portrait with a player's name.
6. When generating in chat, include the requested player's NAME in chat text, not in the image, and no filesystem path. Put the name immediately before the image-generation call when an empty final response is required. Show only the requested accepted illustration; do not repeat previously completed players or publish without the currently applicable authorization.

This is a saved art/source procedure, not a guarantee of likeness or copyright clearance. No live player image, template, sports data or publication configuration was changed by this instruction update.

## Latest portrait authorization

The owner approved the three latest portraits (Paige Bueckers, Kelsey Plum, Aliyah Boston), then said: "all 3 are good you can work on your own now". The earlier per-player approval pause is therefore superseded for this rollout. Read `.github/PORTRAIT_AUTOPILOT.md` and `content/portrait-autopilot.json` FIRST. Generate one player at a time, quality-check, publish the original, verify the live page, and save progress without routine owner approval requests. The FCB portrait rollout task is enabled for approximately hourly continuation. Older paused/review-pending records are historical unless the latest owner instruction changes this again. No new paid services, credential changes, account-privilege changes or unrelated website edits are authorized.

## Authorized website work

The owner manages fullcourtbuckets.com through ChatGPT and has authorized requested website changes, repository commits and publication. Do that work through connected GitHub tools instead of handing the owner code or images to post. These instructions document authorization, not account permissions, and do not bypass platform confirmations.

Production repository: `ryanmoalemi/fullcourtbuckets`. Production branch: `main`. The default may be `master` with obsolete unrelated ADU content. Never merge or deploy it. Do not republish ADU articles. Former ADU paths, including `san-diego-adus.html`, `adu-cost.html`, `entitymap.html`, `jadus.html`, `attached-adus.html`, and the other paths in `REMOVED_ADU_PATHS`, stay as tiny noindex redirect stubs to the matching https://sandiegoadubuilder.com URL (the homepage when that URL is not a live page). Do not put those paths in sitemaps or menus, do not add a Google Analytics tag to the stubs, and do not publish the old article HTML.

## Page section order

Put the most engaging block right under the intro or hero. That means card grids, photos, galleries, interactive tools, scores and stats, and the main story. Keep the full hero title above the fold on desktop and mobile. Do not add a banner, note, or explainer above the title.

Order the rest from most interesting to least. End with methodology, disclosures, notes, source lists, and fine print. Move existing sections only. Do not rewrite or delete the copy. Use real photos, and keep each photo credit with that photo.

Numbered list articles follow `docs/style-guide.md`. The order is the title, the byline and date directly under it, the lead image, one short intro paragraph, then items #1 through #10, then fine print. The intro stays on the title: it introduces the article, gives one verified fact, and teases something the body pays off. Do not put a ranking table, a checklist, a sales grid, or a bottom-line section in that body.

This applies to the homepage, hubs, the author page, the about page, player pages, the article template, and guides. Generated recaps follow the same order. When a disclosure says the sources are linked above, leave that source list above the disclosure so the sentence stays true.

Any page that shows an author byline puts that byline directly under the H1 and above the hero image: photo, name, and date, in that order. News articles, the ratings tracker, the viewership page, card pages, and `/authors/ryan-moalemi/ryans-angel-reese-cards/` all follow it. The author profile at `/authors/ryan-moalemi/` puts the portrait directly under the name, then the bio. `order_news_lead`, the viewership renderer, and `build_reese_cards._hero` emit that order. `automation/test_byline_order.py` fails the build when a published page or one of those generators breaks it.

News articles follow `docs/EDITORIAL_STYLE.md` first, then `docs/style-guide.md`. Read the editorial guide before writing or editing any `/news/` article, including a WNBA bot draft. It covers sentence-case headlines, the matching H1, news card, og/twitter title and JSON-LD headline, openings, filler, evidence, stats-source credit, archive notes, and betting lines. The order is the headline, then the byline and date directly under it, then the lead photo with a short credit line under it, then a quick-cite box when the page has one, then the hook and body. The photo is the same width as the headline and the body at every breakpoint, at a fixed 16:9 crop (`aspect-ratio: 16/9`, `object-fit: cover`, default `object-position: center 20%`). Optional `imageFocal` moves that crop. The same focal point is the `object-position` on news, home, author, and team thumbnails. Social images use a 1.91:1 crop of it. `hero-1200.webp` (and `hero-2x.webp` when the source is wide enough) is the file the article shows. On a 390px-wide phone the headline and the byline come first, then the photo. The lead image keeps its width and height, uses `fetchpriority="high"`, and is not lazy-loaded. `order_news_lead` applies it. The shared rules are `assets/news-lead.css`.

## Opening check

Hard gate for every article and every auto-generated page, before publish. `review/<slug>.json` records it as `opening_check`. Ready requires every flag true. An `opening_override` object with a `reason` is the only skip, and the reason has to say why that page is exempt.

(a) The first paragraph is the single most interesting positive standout in the piece: a record, streak, career high, big game, breakout, trophy, signing, or surprising number. Never a slump, a low stat, an injury, a definition, or background. Rank 3 candidates and pick the best. The rest of the page goes in descending order of interest.

(b) Hook test: the first two sentences must not provoke "so what?".

(c) The hero and og image show the person or team the first paragraph names. Pick the best lead first, then find the photo. Never weaken a lead to fit a photo. Only if no licensed photo exists, fall back to the next-best standout.

(d) No sentence refers to a table, chart, or section the reader cannot see from where it sits. Do not write "the table", "the chart", "below", or "above" for a page element that is not already on screen. A stat can still sit "above her average."

(e) The first mention of a player, team, or topic that has a Full Court Buckets page links to that page (`/wnba/<slug>/`, `/wnbl/players/<slug>/`, `/wnba/teams/<slug>/`, or the topic's own URL). Link out only for a fact this site does not cover: a box score, an official document, or a primary report. Do not send the name to Basketball-Reference, a league site, or any other site in place of our page.

`opening_check` is `{hook, hook_test, photo_match, unseen_refs, lead_candidates, chosen}`. `automation/test_opening_check.py` fails the publish workflow when a news intro breaks the mechanical parts of (a), (c), or (d), or when a player's first own-name link leaves the site while `/wnba/<slug>/` or `/wnbl/players/<slug>/` exists, unless that slug has an `opening_override` reason. Generators that write an intro, including `automation/wnbl_weekly.py`, have to satisfy the same gate. The weekly lead links the standout to her page on this site.

## Adding an article

Read `docs/EDITORIAL_STYLE.md` before writing or editing a post. `automation/test_editorial_style.py` runs on every `/news/` article and blocks a merge when the headline fields disagree, the headline is all caps, a banned filler phrase shows up, the copy credits ESPN as the stats source, a betting section is missing the 21+ / 1-800-GAMBLER line, or a preview whose game date has passed has no archive note linking a recap. Existing ESPN box-score links can stay.

Every post is published at `/news/<slug>/`. The slug does not change. Add `news/<slug>/index.html` (and its images) and one `articles.json` entry with `slug`, `url` (`/news/<slug>/`), `title`, `description`, `category`, `date` (`YYYY-MM-DD`), `image`, and `imageAlt`. Optional `imageFocal` is a CSS object-position for every crop of the lead photo (default `center 20%`). `automation/news_heroes.py` measures a face when it is missing, then writes `imageHero` and the 1.91:1 `imageOg` from `image`. Do not publish a new post at the site root.

The `/news/` hub lists every article from `articles.json`, newest first, with the date, title, one-line summary, and thumbnail. Link the new post from that hub. The generator rebuilds the hub, so do not hand-edit the list. The same generator puts the byline directly under the headline and the lead photo under that byline: "By Ryan Moalemi", with the headshot linked to `/authors/ryan-moalemi/` in the same tab. The date sits on that same line. A quick-cite box follows the photo. The headshot is Ryan's real photo. `images/authors/ryan-moalemi-photo.jpg` is the 600 pixel square used on the author page and in Person JSON-LD. `images/authors/ryan-moalemi-photo-byline.jpg` is the small crop used on posts. Do not retouch either file or replace them with an illustration. It also rebuilds that author page, newest first, from `articles.json`. Article JSON-LD `author` is that Person. `publisher` stays Full Court Buckets. Add `<meta name="author" content="Ryan Moalemi">`. The main menu links to `/news/`. Do not list individual posts or the author page in the menu. Couples is a news feature reached from the News page only, never a menu item and never in player or stats navigation. Breadcrumbs on the post are Home > News > Post, both in the visible trail and in `BreadcrumbList` JSON-LD. The article JSON-LD `url` and `mainEntityOfPage` use the `/news/<slug>/` URL.

Ryan Moalemi approves every story before it goes live. Do not merge a new post to `main` until he has approved it.

End every post with one disclosure, then a link to `/how-we-make-full-court-buckets/` ("How we make Full Court Buckets"). `prepare_article_page` adds it. Every article, whether Ryan wrote it or AI assisted, uses the same note: "How this story was made: Full Court Buckets articles are written by Ryan Moalemi, sometimes with AI assistance, and every stat is checked against official WNBA box scores and the sources cited in the story." "Ryan Moalemi" in that note links to his author page, `/authors/ryan-moalemi/`. Do not name or link the data vendor in the article, the source note, or any other published page text. The ESPN box-score link can stay. Never say "sources linked above" unless the article has an outbound source link above the note; `assert_disclosure_matches_sources` fails the build otherwise. Do not name official FIBA or USA Basketball announcements unless the page links them. Put the note after the box score when the story has one.

The homepage sorts `articles.json` by date, features the newest story, and lists older stories below. Do not hand-edit the homepage story cards. Add the new `/news/<slug>/` URL and `/news/` to `sitemap.xml` and `pages-sitemap.xml`. Do not list a root post URL.

`/how-we-make-full-court-buckets/` explains how the site uses AI. It is styled like `/about/`, listed in `sitemap.xml` and `pages-sitemap.xml`, and linked from the footer, from `/about/`, and from `/authors/ryan-moalemi/`. It is not in the main menu. The header tagline is "Independent WNBA news and analysis".

GitHub Pages has no server redirects. When a post leaves an old root URL, leave a redirect stub at that old path: meta refresh `0`, `rel=canonical` to the new URL, `noindex`, and `location.replace` to the new URL.

On-site navigation opens in the same tab. Do not put `target="_blank"` on menu links, footer links, breadcrumbs, news hub `.news-item` cards, homepage story cards, player cards, team cards, standings links, or other hub and index links. `target="_blank" rel="noopener"` stays on external outbound links and on links inside article body prose, including photo captions and the first player or team mention in a story.

## Angel Reese card collection

Ryan's personal collection lives at `/authors/ryan-moalemi/ryans-angel-reese-cards/`. It is not an article. Do not add it to `articles.json` or the main menu. The page still follows the byline rule: the collection title, then the byline directly under it, then the subtitle, then the hero photo and credit. Do not put the photo behind the title.

The only source for cards, prices, comps, and notes is `data/reese-cards.json`. To add a card or update a value, edit that file and run `python automation/build_reese_cards.py`. The generator rewrites the collection page, the teaser on `/authors/ryan-moalemi/`, the "Ryan's Angel Reese card collection" link on `/wnba/angel-reese/`, and the sitemap entries. Do not hand-edit the HTML.

`current_value` is a number, or the string `unknown` when no verified sale exists. Unknown cards stay on the page with an asterisk and are left out of paid, value, and change. Set `value_label` to `not enough sales to price yet` when a short print has almost no sales: the page shows that sentence, with no up or down badge and no made-up price. Set `include_in_paid` to true on that card so the paid total still includes the eBay order, while value and change leave it out. The summary note names the exclusion. `price_paid_total` is the eBay order total (item + shipping + tax). Put card photos in `images/reese-cards/` and point `photo.front` and `photo.back` at those files. Omit `back` when the listing has no back photo. Label those photos "Photo: eBay seller listing of this card". The hero credit (photographer, license, Wikimedia link) is the `HERO` block in `automation/build_reese_cards.py`. `grade` is `Raw` when the card is ungraded, and the page omits the PSA cert line when `psa_cert` is empty.

## Player pages

Link the first body-text mention of each player, team, or topic to the page we already publish: `/wnba/<slug>/`, `/wnbl/players/<slug>/`, `/wnba/teams/<slug>/`, or that topic's own URL. Use `target="_blank" rel="noopener"` on links inside the article body. Do not link a name to WNBA.com, Basketball-Reference, or any other site when our page exists. A box score, an official document, or a primary report can still link out, because those are facts this site does not cover. Do not create a separate `/players/` system. Use the slug already published in `wnba/<slug>/index.html` and `data/wnba/players-index.json`. If that page does not exist, a Basketball-Reference player link is allowed. Do not create a new player page for an article mention.

Player pages show one visible line under the stats, not inside the collapsed "About these numbers" box: "Built by Full Court Buckets from game data we gather and verify ourselves. Profile text and FAQs drafted with AI tools and checked against the stats on this page. Portrait is an AI illustration. How we make Full Court Buckets" (linked to `/how-we-make-full-court-buckets/`). Do not name a stats source in that line. Leave out "Portrait is an AI illustration." when the page has no AI portrait. The player generator adds that line. Do not change the byline text "By Ryan Moalemi".

FAQ answers, meta descriptions, and JSON-LD that state season averages, games played, or a last game must be built from the same player data as the hero summary and the stats table. Last game includes playoff games. When a page's FAQ, meta description, or JSON-LD disagrees with that data, regenerate those texts from the player data and check them again. If they still disagree, keep only that page's last published HTML, keep publishing every other page, and open a GitHub issue labeled `needs-fix` that names the page and the mismatched values (the page text and the table value). Never leave a mismatched page in limbo, and never take the rest of the site down for one page. `.github/workflows/faq-stat-consistency.yml` runs that same check every day. Mention playoff records in the meta description only when that profile has playoff stats. The JSON-LD WebPage `name` matches the `<title>` (`Stats & Profile`, not `Stats & Player Profile`). Do not publish a player page with no season stats: those pages are `noindex` and are left out of the sitemap.

Do not bump visible "Last updated" or "Stats updated" dates, JSON-LD `dateModified`, or sitemap `lastmod` unless the page's data hash actually changed. A rebuild that does not change the data keeps the previous date. The same rule applies to `/standings/`. Once every team has finished the same full regular-season schedule, label that page "Final 2026 regular-season standings" (use the season year on the file).

Every AI-assisted piece, including titles, meta descriptions, alt text, and structured data, is fact-checked against the page data before publish. Do not invent stats, dates, or freshness.

When a player's saved `current_team` changes from one non-null team to a different non-null team, `automation/wnba_sync.py` prepends a `team_changes` entry on `data/wnba/players/<slug>.json`: `from`, `to`, and `date` (the America/Los_Angeles calendar date, `YYYY-MM-DD`). Newest stays first. The player page shows a small label `Team change`, then `Joined the <To Team> from the <From Team> on <Mon D, YYYY>` (for example, `Joined the Sparks from the Liberty on Oct 3, 2026`). Do not write Moved. The feed does not say whether it was a trade, a signing, or a waiver claim. Do not record a null transition, including a player leaving or returning to the active feed. Keep earlier entries. Do not loosen the active-player shrink guard for this.

## Standing article rules (Ryan, Oct 27, 2026)
Full text in `docs/EDITORIAL_STYLE.md` ("Standing article rules"); `automation/test_article_rules.py` checks the mechanical parts.
1. Verify every outside number (other outlets, AI tools, our own drafts) against the official box score or another primary source before use.
2. Use FCB's own datasets and tools for original data hooks only where a journalist would genuinely link to them. Tables go high on the page with methods, sources, a data-through date and a CSV. News articles may put the 16:9 lead photo and a one-line opening above the first table (front matter `data_table_first: true`); data pages and tools keep nothing above the table (see `docs/EDITORIAL_STYLE.md`).
3. Scope claims to the data ("since 2002", not "ever"). Never write "guaranteed". Quote official wording for records.
4. Before writing, check what's trending on X, Reddit and in the news, and read that day's (and older, if useful) articles on the topic. Add every idea that truly improves ours, after verifying it.
5. After publishing, check the live page: title and meta, internal links, play-by-play links and CSV downloads. A `data/seo-meta.json` override needs a manual publish run, because the workflow skips `data/`.
6. Never ask for credit or attribution; say the data is free to use. FCB's own data, charts, embeds, CSVs and dataset metadata are CC0 (https://creativecommons.org/publicdomain/zero/1.0/), labeled "Free to use and republish (CC0)". Never label FCB data CC BY; `citation.CC0` is the constant. Third-party photos keep their own CC BY / CC BY-SA credits.
7. Every page has SEO meta, breadcrumbs with BreadcrumbList JSON-LD, and a clear H1/H2 structure.

## Standing owner instruction: handle the complete publication

The owner directed: "remember always get your github write publish permissions don't ask me to post anything". Discover and use the connected read/write tools, read the current target files, and perform uploads, commits, publication and live verification here. Do not ask the owner to post code, manually upload approved files, or resend originals already in the conversation or preserved Drive storage.

Missing tools in the initial list are not proof of read-only access. Discover and attempt the appropriate authorized write before making an access claim. A file-download failure is a transport error, not a GitHub permission error. Use `.github/PORTRAIT_UPLOAD.md`, not new per-player infrastructure. Never claim permanent privileges or grant yourself permissions. Request owner intervention only when an actual error establishes a necessary authorization step unavailable through the connected tools.

## Read, write, and verify

1. Discover current tools and read current main and the relevant records. Use update_file with the current blob SHA, or create_blob/create_tree/create_commit/update_ref for atomic multi-file edits. Never force-push or discard concurrent changes.
2. Preserve domain, hosting, credentials, unrelated content, permanent IDs, sports data and the daily/weekly statistics updater. Do not buy additional services.
3. Run relevant existing tests. Verify deployment and actual public pages/images. Generation, local saves, Git blobs, commits, successful HTTP responses and deployment steps alone are not proof of publication. Verification scripts must use headless browsers. Those browsers are not counted in Google Analytics: the shared gtag snippet does not load when `navigator.webdriver` is set, the user agent looks like a headless browser or bot, or the window size is 0.
4. Report real blockers accurately. Do not request reconnection when existing writes work, or claim repository notes guarantee future tool availability.

## Approved uniform artwork and page design

Use one recognizable editorial head-and-shoulders/upper-chest illustration, natural expression, realistic proportions, crisp polished shading, plain WHITE basketball top with BLACK trim, and genuine transparent background. No lettering, logos, jersey numbers, poster, scenery, webpage graphics or frame within the image. Generate one person per call, not grids. Preserve recent approved source files as style references, never copy their faces to other identities. Self-review the intended likeness and format; park bad results instead of publishing a wrong person or repeatedly generating posters.

The approved compact desktop/mobile template stays unchanged: purple gradient, circles, faint outlined number, side-by-side mobile name and portrait, and stats directly below. No square number card or visible portrait caption. Names, teams, jersey numbers and statistics remain HTML; provenance remains in source notes/metadata. Do not create a competing page-layout implementation.

Published AI player portraits under `images/players/` carry IPTC `DigitalSourceType` `http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia`. Set it with exiftool and do not change the pixels. Leave `portrait-masters/` and `portrait-handoff/` as the exact original bytes: the SHA-256 in those filenames must still match the file. Do not put that tag on Wikimedia photos, team photos, or Ryan's real headshot. Reapply the tag to a published portrait after an exact-byte upload.

## Full-resolution original handling

Preserve every generated master immediately under a unique player-ID/slug/SHA256 filename and in connected Drive. Require a genuine transparent PNG normally at least 1024px on both sides. Publish the whole original unchanged to `images/players/<exact-slug>/portrait.png`; the existing folder mapper and responsive crop handle it. No resizing, recompression, stretching, thumbnail export or upscaling. Caitlin's historical 640x650 export is not an instruction to shrink new originals.

The old 160/192/256/480px portraits remain unfinished under the improved quality standard even when a historical exception allows them to render. Replace them next for active players, then finish other active players and the archive. Preserve already verified full-quality artwork. Reconcile receipts/live files before repeating work; a stale pending record is not proof of failure.

## Existing whole-file upload and mandatory checks

Read `.github/PORTRAIT_UPLOAD.md` and the current upload request/workflow. Use the existing Drive/temporary-native-Doc sourceUri handoff and portrait-upload.yml. Do not use a resampled Google contentUri, expired/guessed URLs, manual base64 chunks or a new workflow per player. Preserve the master and delete only the temporary handoff Doc after transfer. Serialize uploads and reconcile publication before submitting the next request.

The existing pipeline is build_players.py, apply_portraits.py with folder mapping, then rollout_player_design.py. Every publication must pass verify_portraits.py with actual image decoding, approved ID/name/slug/checksum binding, public file hashes, and Chromium/WebKit desktop/mobile checks. Inspect actual selected-player screenshots in the portrait-live-verification artifact. A placeholder is not a completed portrait. Record precise results and do not claim the whole stats strip fits on all phones when it does not.

## Autonomous progress

Save results, leases and blockers in content/portrait-autopilot.json and per-player upload receipts. Up to three players per scheduled run, generated and published sequentially. Notify after ten newly verified portraits, completion, or an actionable blocker, not for routine approval. If a capability is actually unavailable, keep live pages intact, record the error and pause when it blocks all progress. Disable the portrait task when the existing queue is complete; leave the statistics updater running.

## Real licensed photos (2026-10-21)

Ryan approved real Wikimedia Commons photos for player pages, one player at a time for the first 5, then bulk. Only CC BY, CC BY-SA or public domain (never ND or NC). Cut out with rembg `birefnet-general-lite` (BiRefNet portrait runs out of memory on the box), keep the largest component, tighten alpha, 1px erosion, light 0.7px feather, decontaminate edge color. Hair and arm edges must stay sharp. Check every cutout at 200% on dark and light backgrounds before publishing; reject halos, fuzz, missing limbs or background chunks. Crop so the torso runs to the bottom edge of the image so it sits flush on the line above the stats. Publish to `images/players/<slug>/portrait.webp` with exiftool title/creator/rights/PersonInImage (no AI DigitalSourceType tag), add the slug to `content/player-photographs.json` and the credit (author, Commons file URL, license, license URL, changes) to `content/player-photo-credits.json`. `apply_portraits.py` prints the credit in the small line under the stats and at the top of Sources, never as a caption on or under the photo.

## SEO completeness (owner standing rule, 2026-10-27)

Every indexable page needs a unique title and meta description, canonical, og:title/description/url/image and twitter:card/title, compact visible breadcrumbs directly above the single H1 with matching `BreadcrumbList` JSON-LD, and descriptive H2/H3 subheadings. `automation/breadcrumbs.py` fills missing breadcrumbs (and the homepage H1) after every build; `social_meta.py` fills missing OG/Twitter text tags. Play-by-play trails are Home > WNBA > 2026 Finals > Game N > Play-by-play (`breadcrumbs.pbp_trail`). `automation/test_seo_completeness.py` fails the build when any page misses one.

## Dynamic sections (owner standing rule, 2026-10-27)

Any text that changes after a game (series score, next game, schedule results, attendance totals, "Game N is Thursday") must not be hand-written on an evergreen page. Wrap it in a marked section and let `automation/dynamic_sections.py` fill it:

`<p data-fcb-dynamic="series-status" data-fcb-source="data/games data/finals-schedule.json" data-fcb-updated="YYYY-MM-DD">…</p><!--/fcb-dynamic-->`

- Kinds: `series-status` (optional `data-fcb-team="GS"`/`"ATL"`), `finals-schedule`, `next-game`, `finals-attendance-lead`, `finals-attendance-counter`, `finals-attendance-data`.
- Sources: results from `data/games/`, unplayed games from `data/finals-schedule.json`, attendance from `data/finals-attendance.json`. Update the data, never the rendered text.
- The renderer runs in `fcb-wnba.yml` (after every final) and `publish-articles.yml`, after `breadcrumbs.py`. `dynamic_sections.py --check` (and `test_dynamic_sections.py`) fails on a section older than the latest final or on stale wording outside a section.
- Dated news stories may keep their own body text; their descriptions and cards may not say "Game N is <day>".
