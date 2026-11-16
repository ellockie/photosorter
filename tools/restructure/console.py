"""What a run prints: the frames around a step, and whose voice a line is in.
"""

import re
import shutil
import sys

from .base import (
    FAILED, canonicalise, colourise,
)

# --------------------------------------------------------------------------
# Frames -- the two lines of a run that somebody has to read
# --------------------------------------------------------------------------
#
# A run prints thousands of lines and two of them decide what happens next:
# did this step leave anything for a person, and did the run as a whole
# succeed. In a wall of renames both scroll past. So each step closes with a
# framed verdict, and the run closes with the issues it gathered and then the
# summary -- framed, coloured, and the last thing on the screen.
#
# Box-drawing characters where the console can encode them, ASCII where it
# cannot. This prints to whatever code page the machine happens to have, and a
# UnicodeEncodeError raised while drawing the summary would lose the very
# lines the frame exists to make unmissable.

FRAME_LIGHT = {
    "tl": "\u250c",
    "tr": "\u2510",
    "bl": "\u2514",
    "br": "\u2518",
    "h": "\u2500",
    "v": "\u2502",
}
FRAME_HEAVY = {
    "tl": "\u2554",
    "tr": "\u2557",
    "bl": "\u255a",
    "br": "\u255d",
    "h": "\u2550",
    "v": "\u2551",
}
FRAME_LIGHT_ASCII = {"tl": "+", "tr": "+", "bl": "+", "br": "+", "h": "-", "v": "|"}
FRAME_HEAVY_ASCII = {"tl": "+", "tr": "+", "bl": "+", "br": "+", "h": "=", "v": "|"}

GLYPHS = {"tick": "\u2714", "cross": "\u2716", "warn": "\u25b6", "dot": "\u2022"}
# Bracketed rather than spelled out: the summary already says OK or FAILED in
# the column beside the mark, and a glyph that repeats the word reads as a
# stutter ("OK OK  6. ...").
GLYPHS_ASCII = {"tick": "[+]", "cross": "[!]", "warn": "[~]", "dot": "*"}

# One column for the mark whichever set is in use, so the outcome words below
# each other line up: a box-drawing tick is one character wide and its ASCII
# stand-in is three.
GLYPH_WIDTH = 3

# Wide enough to hold a step title, narrow enough that the eye takes the box
# in as one shape rather than reading along it.
FRAME_MAX_WIDTH = 100
FRAME_MIN_WIDTH = 44

# Every frame stands two columns in from the left edge. A box flush against
# the edge of the window reads as part of the window; two columns of nothing
# are what make it read as a thing placed on the page, and they give the eye
# the vertical line to run down when several frames follow each other. Taken
# off the width rather than added to it, so a frame still fits the terminal it
# is indented inside.
FRAME_MARGIN = "  "

# How many items of one kind a step's own verdict lists before it stops. The
# end-of-run block lists every one of them; a step that flagged four hundred
# folders must not push its own headline off the screen.
STEP_VERDICT_ITEMS = 8


def console_can_print(text):
    """True when stdout's encoding can carry ``text``.

    Asked of the box characters and the glyphs before either is used, so a
    console on a legacy code page gets the ASCII frame instead of a traceback.
    """
    encoding = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        text.encode(encoding)
    except (LookupError, UnicodeError):
        return False
    return True


def frame_chars(heavy=False):
    if console_can_print(FRAME_LIGHT["h"] + FRAME_HEAVY["h"]):
        return FRAME_HEAVY if heavy else FRAME_LIGHT
    return FRAME_HEAVY_ASCII if heavy else FRAME_LIGHT_ASCII


def glyph(name):
    """The mark that goes with the frame -- and it goes with the frame.

    Asked against the box characters as well as the glyph itself, so a console
    that gets the ASCII frame gets the ASCII marks with it. A bullet is
    encodable on code pages that no box character survives, and one Unicode
    mark inside a box made of plus signs reads as a mistake.
    """
    if console_can_print(FRAME_LIGHT["h"] + FRAME_HEAVY["h"] + GLYPHS[name]):
        return GLYPHS[name]
    return GLYPHS_ASCII[name]


def frame_width():
    return max(
        FRAME_MIN_WIDTH,
        min(
            shutil.get_terminal_size((100, 24)).columns - 1 - len(FRAME_MARGIN),
            FRAME_MAX_WIDTH,
        ),
    )


def line(key, text, rendered=None):
    """One line of a frame: its colour, its text, and how to print it.

    ``text`` is what the box is measured against and ``rendered`` is what goes
    on the screen, so a line that colours only part of itself -- the outcome
    word of a summary row -- still pads to the right edge.
    """
    return (key, text, rendered)


def frame(title, lines, key, colour, heavy=False, closed=True):
    """Print ``lines`` inside a titled box drawn in ``key``'s colour.

    Each line keeps its own colour, so an OK and a FAILED read apart inside
    one box.

    ``closed=False`` leaves the right edge open, which is what a list of paths
    wants: the full path is the actionable half of an issue, and padding or
    truncating it to fit a box would make it uncopyable. A line too long for a
    closed box loses its right edge for the same reason, rather than the box
    losing its shape.
    """
    box = frame_chars(heavy)
    width = frame_width()
    head = box["tl"] + box["h"]
    if title:
        head += " %s " % title
    head += box["h"] * max(1, width - len(head) - 1) + box["tr"]
    print(FRAME_MARGIN + colourise(head, key, colour))

    edge = colourise(box["v"], key, colour)
    inner = width - 4  # "| " ... " |"
    for line_key, text, rendered in lines:
        body = rendered if rendered is not None else colourise(text, line_key, colour)
        if closed and len(text) <= inner:
            print(
                "%s%s %s%s %s"
                % (FRAME_MARGIN, edge, body, " " * (inner - len(text)), edge)
            )
        else:
            print("%s%s %s" % (FRAME_MARGIN, edge, body))
    print(
        FRAME_MARGIN
        + colourise(box["bl"] + box["h"] * (width - 2) + box["br"], key, colour)
    )


def banner(headline, detail, key, colour):
    """The verdict: one heavy box, centred, and nothing else near it.

    This is the last thing a run prints and the one line somebody reading over
    a shoulder should be able to act on -- so it says the outcome in words, in
    colour, inside a frame of its own, rather than leaving it to be inferred
    from an exit code.
    """
    box = frame_chars(heavy=True)
    width = frame_width()
    inner = width - 4
    edge = colourise(box["v"], key, colour)
    print(
        FRAME_MARGIN
        + colourise(box["tl"] + box["h"] * (width - 2) + box["tr"], key, colour)
    )
    for text, emphasis in (("", False), (headline, True), (detail, False), ("", False)):
        text = text[:inner]
        pad = inner - len(text)
        left = pad // 2
        body = colourise(text, key, colour)
        if emphasis and colour and text:
            body = "\033[1m" + body
        print(
            "%s%s %s%s%s %s"
            % (FRAME_MARGIN, edge, " " * left, body, " " * (pad - left), edge)
        )
    print(
        FRAME_MARGIN
        + colourise(box["bl"] + box["h"] * (width - 2) + box["br"], key, colour)
    )


# --------------------------------------------------------------------------
# Whose voice a line is in
# --------------------------------------------------------------------------
#
# This tool prints two kinds of line: the ones it says itself, and the ones it
# relays from a tool it called -- the canonicaliser, the grouper, the
# companion-matching engine, ExifTool. Told apart they are a run; run together
# they are a wall, and "which of these was the restructurer complaining about?"
# is a question somebody ends up asking at the wrong moment.
#
# So everything this tool says itself is tagged and cyan, and everything it
# relays is neither. The tag is the whole of the distinction and it is always
# the same colour, whatever the line means: the colour says who is speaking,
# the message keeps whatever colour its meaning already earned.
#
# ok / warn / FAILED mean something -- something finished, something wants a
# look, something broke -- and keep their green, yellow and red. "bold" and
# "dim" are emphasis rather than meaning, so those are the ones that become
# cyan: this tool speaking normally, loudly or quietly.
#
# The frames are exempt. A frame is already unmistakably this tool's, it is
# already coloured by what it is saying, and a tag inside a box would only
# take width away from the paths in it.

SPEAKER_TAG = " [restructure] "
SPEAKER_GUTTER = " " * len(SPEAKER_TAG)
SPEAKER_COLOUR = "\033[96m"  # bright cyan
SPEAKER_EMPHASIS = {"bold": "\033[1;96m", "dim": "\033[2;96m"}
COLOUR_OFF = "\033[0m"

# The keys whose colour is a statement about the message, not about the
# speaker, and which therefore survive being spoken by this tool.
MEANS_SOMETHING = ("ok", "warn", FAILED)

# A move reports as two lines carrying the canonicaliser's prefixes (T8), which
# are of equal width: the source and the target path start in one column, so
# the eye runs straight down to the character where they part. ``speak`` knows
# the target line by its prefix and gives it the same hue one step darker --
# different enough to tell which line is which, close enough that the pair
# still reads as one thing said.
MOVE_FROM_PREFIX = canonicalise.RENAME_FROM_PREFIX
MOVE_TO_PREFIX = canonicalise.RENAME_TO_PREFIX


def move_pair(source, target):
    """One move as two column-aligned lines: where it is, where it goes."""
    return "%s%s\n%s%s" % (MOVE_FROM_PREFIX, source, MOVE_TO_PREFIX, target)


def move_pairs(moves):
    """``[(source, target)]`` as consecutive ``move_pair`` blocks."""
    return "\n".join(move_pair(source, target) for source, target in moves)


def target_shade(escape):
    """The same colour, one step darker: bright yellow -> yellow, and so on.

    Only the foreground number changes; bold or faint stays as it was.
    """
    return re.sub(r"(?<=[\[;])9([0-7])(?=[;m])", r"3\1", escape)


def speak(message, key, colour):
    """Render one of this tool's own lines: tagged, and cyan unless it means
    something else.

    A message that spans lines is tagged once and gutter-aligned after that,
    so a two-line rename report reads as one thing said rather than two. Blank
    lines stay blank: a spacer with a tag on it is not a spacer.
    """
    lines, tagged = [], False
    for text in message.split("\n"):
        if not text.strip():
            lines.append("")
            continue
        if colour:
            shade = (
                canonicalise.COLOURS.get(key, "")
                if key in MEANS_SOMETHING
                else SPEAKER_EMPHASIS.get(key, SPEAKER_COLOUR)
            )
            if text.startswith(MOVE_TO_PREFIX):
                shade = target_shade(shade)
            body = shade + text + COLOUR_OFF
        else:
            body = text
        lines.append(
            "%s %s"
            % (
                (
                    (
                        SPEAKER_COLOUR + SPEAKER_TAG + COLOUR_OFF
                        if colour
                        else SPEAKER_TAG
                    )
                    if not tagged
                    else SPEAKER_GUTTER
                ),
                body,
            )
        )
        tagged = True
    return "\n".join(lines)
