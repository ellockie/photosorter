# Archive Standard — rationale and history

Why the rules in [`ARCHIVE_STANDARD.md`](../ARCHIVE_STANDARD.md) are the way they are:
the reasoning that used to sit between the rule tables, the questions v1.0 settled,
and every amendment since, newest first. Nothing here is normative — where this
document and the standard disagree, the standard is right and this is out of date.

It exists because a rule whose argument has been deleted gets re-argued from scratch
in a year. When a rule is amended, its reasoning and its migration are recorded here
in the same change. Section numbers and rule IDs are the standard's.

## §0.1 — why a derivative nobody can place simply waits

**Settled — v1.0.** This section used to ask whether event-level attribution
was enough, or whether D3 should demand the sub-event folder. C3 answers it:
the only dated folder that may hold an `__EDITED` is a leaf, so "the event
folder" can only ever have meant the leaf, and the question was really about
what happens to a derivative nobody can place that precisely. D3a says: nothing
happens to it. It waits in `__PROCESSED`, reported, which is where D4 already
put it.

## §2 — why the count letter is `n` and not `d`

`d` is the **legacy spelling of `n`** (C15a): read forever, written never. It
was the wrong letter, because it read as "days" and a group's children are as
often sub-events of one day as they are days of a trip — `(d=4)` on a Saturday
split into four hours claimed four days. `n` claims only that four nested dated
folders are in there, which is all a group ever counted.

## §2 — why `e` counts subjects and `c` exists

**`e` counts subjects, not files, and `c` is why.** One sidecar per media file is
the norm (X4), so the useful question is how many media are *covered*, not how
many `._exif` are lying about. Counting files let one fault mask another: two
sidecars naming the JPG and none naming the RAW totalled two against two media
and reported nothing at all. Split in two, that folder reads `e=1_c=1` — one
subject covered, one file too many — and both faults are visible.

In a folder in order, every subject is covered, so `e` is silent and `c` absent.
`c` is what companion placement (§6) settles: it compares the clashing files by
checksum and parks the loser, after which `c` goes and `e` matches.

## §3 — how a group's name was written before

Up to v1.0 the
same four parts were written the other way round,
`…__09.31.29#2026-08-20_(Thu)__11.06.58 - ____GROUP____(d=31) - Polska`, which
put the longest run of digits in the name where the eye lands first and pushed
the one word anybody scans for off the end of the column. v1.2 wrote today's
order with a space before the marker and another before the end —
`…__09.31.29 __GROUP[ Polska ] ___2026-08-20…` — which split one name into
three words a narrow Explorer column wraps between (C15b).

## §3 — why the span is written into the name

**Why the span is written out and not computed.** Every other derived field in
this document is written into the name too — the counts, the weekday, the
group marker — for one reason: the archive is browsed by people in Explorer
and by tools that have not walked the subtree. A trip's dates are the first
thing a person wants from a folder they are looking at rather than opening, and
the second thing a checker wants before it decides whether to descend at all.

## §4 — the questions v1.0 settled (Q1, Q4–Q6a)

The questions this section carried are answered, and each answer is a rule
above rather than a note here. They keep the numbers they were asked under, so
the gaps are real: 4 and 5 below were 4 and 5 in the draft, and 2 and 3 were
settled in earlier versions and struck then.

- **Q1 — where does a collision loser go?** In the `__DUPLICATES` of its own
  **dated folder** — S7. *This reverses the v1.0 answer*, which pooled a year's
  losers at the year level on the reasoning that a single folder is a review
  somebody can sit down and do. That held only until the first one had to be
  put back: two levels above its event, nothing but the file's own name says
  where it came from, and the pooled folder survives no reorganisation of the
  year around it. Parked beside the file whose name it lost, a loser travels
  with its event and is reviewed with the shots it belongs to. The year-level
  folder is kept readable, and is written only for a loser that has no dated
  folder to be parked in (S7b).
- **Q4 — where does a whole trip's `.gpx` go?** In the group's own
  `__GEOLOCATIONS` — C3a. It is the single exception to "a group holds no
  files", and it is drawn narrowly: geodata only, excluded from the span and
  the counts, never auto-populated. What made a group cheap to walk was that
  there is nothing in it to review, and a track does not change that. The
  alternatives both damaged something real — filing a fortnight under the day
  it started says something false, splitting it per day edits the recording to
  fit the folders.
- **Q5 — may the tool create the `__TO_LABEL__` child C4 calls for?** Yes — C4 —
  under `--apply` and after a prompt. What N6, D4 and V4 refuse is *invention*:
  a date deduced from a filename, a name deduced from contents. This child
  invents neither. Its day comes from N7 and its time from N3, and
  `__TO_LABEL__` is the refusal to name it. Prompting is what keeps a
  mechanical move from being a silent one.
- **Q6 — what happens when C12 moves a group across a month folder?** It moves —
  C12 — under `--apply` and after a prompt, one per group. P5 is kept, which
  the report-only alternative gave up on, and no fortnight of someone's life
  changes month unannounced, which is what made moving it automatically the
  wrong answer.
- **Q6a — and a leaf under the wrong month?** It moves too — P5, v1.1 — under
  `--apply` and after one confirmation for the whole run. The report-only
  answer was the wrong one for the same reason it was wrong for a group: a
  finding that is correct, mechanical and repeated on every run is a finding
  people learn to scroll past, and the folder stays in the wrong month for
  years. A leaf is a smaller surprise than a fortnight, so the prompt is
  smaller too — one for the run rather than one per folder — but it is still
  asked, because a day changing month is still somebody's day moving.

Settling is not implementing. Q1 is what the placement pass already does; Q4 is
a folder a person files into; Q5 and Q6 are implemented by step 8's
prompted migrations. Unknown or ambiguous attribution is still reported.

## §6 — what X10's locality buys, and what it cost

The gain is that a sidecar moves when its folder moves, so a `__RAW` dragged
anywhere arrives intact — the class of bug `companion_reconciliation.py` exists
to repair. The cost is a migration of the sidecars already in the archive, which
the fixing tool reports and moves.

## §6 — why generated previews carry a compound suffix

The one thing X6a settles that the camera forms did not: a generated preview is
a JPEG, so `Path.suffix` reads `.jpg` and the X2 rule — match on the trailing
extension — would count it as media. Matching the *longest* trailing extension,
compound forms first, is what keeps X7 true for a file the standard now expects
tools to write.

## Amendment history, newest first

### v1.8 — a folder's hashes are written down, and a file the NAS already holds is parked

One new section, 6.1 (M1-M9), and one new subfolder, `__NAS_DUPLICATES` (S8).

The archive had a place for hashes (`__HASHES`) and nothing in it, so the only
way to learn whether a photograph was already held was to read it. A permanent
archive on a NAS cannot be asked that cheaply from a PC, and a second copy of a
folder nobody could tell was a copy is exactly what T1 makes expensive to
undo. The manifest is the answer that needs no server: one tab-separated file
per dated folder, written once, travelling with the folder, advisory enough
(M5) that a stale one costs a re-hash and never a wrong answer. An index built
over the archive is then a cache of manifests, rebuildable from them (M7).

`__NAS_DUPLICATES` is parked in the event like `__DUPLICATES` (S7) and for the
same reason, but is not pooled with it: a collision loser has its twin beside
it, this one has its twin on another machine, and a person emptying either
folder needs to know which they are looking at.

**The migration is nothing yet**: no existing folder is renamed, and no manifest
exists until a tool is run on purpose with `--apply`. M6 is a stated exception
to T2 (a regenerable file may be replaced), not a loosening of it.

### v1.7 — a file's stamp is the local time it was taken

One new section, 5.3 (K1-K11). Until now the leading stamp was whatever the
camera's clock said, and a camera's clock is wrong more often than right: it
misses DST, is not reset on a trip, and drifts. Two cameras at one event then
interleave out of order however carefully the folder is sorted. The stamp is
now the local time the shot was taken, derived -- never written into EXIF --
from the camera's untouched reading and one record of what its clock was
doing (`timezone.json`). Phones are taken as right; a camera nobody recorded
anything about is taken as right at home and as still on home time abroad.

**The migration is restructure step 0**, folder by folder, each one asked
about. It is reversible by editing the record and running it again, because
every stamp is worked out from the reading rather than from the name.

### v1.6 — a group's name, shortened and made whole

Two amendments, to C1/N9 and to C7/C9, with C15c to carry the old spellings:
the marker is `___GROUP___` — three underscores each side, so it joins the
start stamp and the description's bracket the same way the span end does — and
the span end is **always the full stamp**, date included, even on a group that
closes the day it opened.

    2026-09-15_(Tue)__04.44.37___GROUP_[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=13)
    2026-09-15_(Tue)__04.44.37___GROUP___[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=13)

One shape for the end means a reader and a parser never ask which of two forms
a name is in. **The migration is the rename itself**: C15c keeps `___GROUP_[`
and the time-only end readable, and C11 rewrites a group whenever a run touches
its subtree.

### v1.5 — a motion photo's video is extracted

One new rule, X16, and `__VIDEOS_EXTRACTED` moved from reserved to written.

A motion photo keeps a few seconds of video inside the still, after the JPEG's
end-of-image marker, where nothing but the phone's own gallery plays it back.
Left there, the clip is as good as lost. It is now lifted out, and filed as
a **companion** of the still rather than as a video in its own right: named
after the still (X1), sitting one level below
it (X10), never counted as media. That is what makes an extraction travel when
its still is regrouped, renamed or moved into `__RESIZED` — the engine that
already carries sidecars, previews and OCR text carries it too — and what keeps
it from being offered as a second representative of the same moment.

Why not the top level, as V1 does for a video: V1's video *is* the shot. An
extracted motion clip is part of a shot whose representative is the still,
and two representatives for one moment is exactly what F5 exists to prevent.

`__EXTRACTED_VIDEOS` stays what S5 made it — read, never written. The name the
standard reserved is the one written.

The migration is pass 7 of reconciliation: every existing motion photo has its
video extracted under `--apply`. Nothing already on disk is renamed.

### v1.4 — a group's start follows its earliest day

Two amendments, to C5/C11 and a new C1a, each implemented in step 6.

**The start date is maintained, not frozen.** C5 read the start off the
earliest file but step 6 refused to write any date other than the one the folder
already had, so a group whose earliest child turned out to be from the evening
before — `…2026-09-19_(Sat)__11.34.52 - Dolina Torla-Ordesa` holding
`2026-09-18_(Fri)__21.30.31 - …` — was reported on every run and fixed by
none. And the opposite case went unnoticed: `Dzien 2`, dated 09-22, holding only
days of 09-23, was given 09-22 with a 09-23 time. The date now comes off the
earliest dated folder beneath, which is a name somebody already gave a day —
not off a file, so a stray cannot move it — and C12 finally has a way to be
reached: a start that crosses a month is written where the group stands, and
step 8 offers the move.

**Undated grouping folders are stamped (C1a).** A folder called `Powrot`
holding the last two days of a trip was reported as an unrecognised directory
(S1) and nothing more. It is a group in every respect but its name, and the name
it has is what a person called it, so it becomes the description.

The migration is, again, the rename itself.

### v1.3 — a group's name, joined up

One amendment, to C1, C6 and N9, with C15b to carry the old spelling: the space
before the marker and the space before the span end go, and the marker gains a
third leading underscore and a trailing one.

    2026-09-15_(Tue)__04.44.37 __GROUP[ Hiszpania ] ___2026-09-24_(Thu)__02.01.41_(n=101)
    2026-09-15_(Tue)__04.44.37___GROUP_[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=101)

What was wrong with the first: the spaces made one name read as three words,
and Explorer wraps a long name at a space — so a narrow column broke a group
between its marker and its span, the one place a name should never be cut. And
the marker's two underscores against the end's three made the name's two joins
look like different things when they are the same thing. Now both are `___`,
the machinery carries no space at all, and the padding inside the brackets is
the only air left, around the one part a person wrote.

**The migration is the rename itself**, as it was for v1.2: C15b keeps the
spaced spelling readable, and C11 rewrites a group whenever a run touches its
subtree. Sibling order does not move — the start stamp in front of the change
is fixed-width.

### v1.2 — a group's name, rearranged

One amendment, to C1 and C6–C9: the span end moves off the start stamp and onto
the end of the name, the marker loses its four-underscore spelling, the
description moves into padded brackets between the two, and the count letter
`d` becomes `n` behind an underscore of its own (C6a).

    2026-08-14_(Fri)__09.31.29#2026-08-20_(Thu)__11.06.58 - ____GROUP____(d=31) - Polska
    2026-08-14_(Fri)__09.31.29 __GROUP[ Polska ] ___2026-08-20_(Thu)__11.06.58_(n=31)

What was wrong with the first: everything a tool maintains sat in front of
everything a person wrote, so the longest run of digits in the name landed where
the eye does and "Polska" fell off the end of the column. And `d` read as
"days", which a group's children need not be — a Saturday split into four hours
carried `(d=4)`, claiming four days that did not exist.

**The migration is the rename itself.** No folder needs converting ahead of
time: every earlier shape still parses (C15a), and C11 already has any run that
touches a subtree rewriting the group above it, in the current convention. An
archive converts as it is worked on, and a name in the old shape is correct
until then.

### v1.1 — three findings that could only ever be reported

Each of these was a rule the checker could state and the fixer could not act
on, so it was restated on every run until people stopped reading it. The
amendment in each case is the migration, and each is implemented in the same
change.

- **P5 — a dated leaf under the wrong month is moved**, as C12 already moved a
  group (Q6a). One confirmation for the run; the date comes from the folder's
  own name and nowhere else (N6).
- **X4/H9 — an orphaned companion is parked in `__ORPHANS`** instead of being
  left in place. The old answer kept the record (X3) at the cost of leaving
  the archive permanently non-compliant where it sat: a sidecar naming a file
  directly above it that was not there. `__ORPHANS` is a parking area by H2's
  location rule, joining `__EMPTY_SUBFOLDERS` in H4's now two-member set, and
  the migration is "run steps 7,8 with `--apply`" — nothing is deleted, and a
  parking area is never walked into twice.
- **J4 — a `__LOGS` belongs directly under a year folder**, which is where J1
  already put one. The exemption in J2 was written without a level attached,
  so a `__LOGS` anywhere in a tree was invisible. It is now reported where J1
  does not put it, and still never walked into, so no journal's contents are
  read either way. There is no migration: where a stray journal belongs is a
  person's decision (L5).
