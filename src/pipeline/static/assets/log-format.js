// How a log line is styled. Pure functions, no DOM, so they can be tested with node.
// classifyLine says what the whole line is; tokenizeLine picks out the parts inside
// it. Both only add styling: the tokens always join back to the original text.

// First match wins, so the alarming kinds come before the cheerful ones.
const LINE_KINDS = [
  ["error", /^\s*!!!|\b(Traceback|FAILED|GrouperLostFiles)\b|\bwent missing\b|\bcould not\b|\bexited with code\b|\bfailed:/i],
  ["action", /^\s*>>>|^\s*Waiting for you\b|^Launching grouper\b/],
  ["warning", /^\s*!\s|^\s*-? ?left [^:]+:|\bstill unnamed\b|\bnot available\b|\bskipping\b|^Leaving [1-9]|\bexcluded from\b/],
  ["success", /^All .*(accounted for|already exist)|^Run finished\b|\bdismissed\b|^Answered\b/],
  ["progress", /^\s*\.\.\. |^\s*(before|after):\s/],
  ["heading", /^(Came in|Processed|Set aside|Needs a look|Verified|Final folders)\b.*:$|^Time so far:/],
  ["summary", /^(Migrated|Separated|Classified|Moved|NAS harvest|Ingested|Relocated|Quarantined|Removed|Generated|Discovered|Re-dated|Renamed|Prepared|Sorted|Extracted|Grouped|Reconciled \d|Now under|Intake:|Extra messages:|Cameras in)/],
  ["timing", /^\s*time:|^\d+(h|m|s)( \d+[ms])? [a-z-]+ \(\d+%\)$/],
  ["item", /^\s*(-|->) /],
];

export function classifyLine(line) {
  const found = LINE_KINDS.find(([, pattern]) => pattern.test(line));
  return found ? found[0] : "info";
}

// Alternatives are tried left to right at each position: the longer, more specific
// shapes (paths, folder names, file names) have to come before bare numbers.
const TOKENS = new RegExp(
  [
    // c:\a b\c -- spaces only inside a segment that another backslash closes
    String.raw`(?<path>\b[A-Za-z]:\\(?:[^\\:|*?"<>]+\\)*[^\\:\s|*?"<>,]*|\b\d{4}\\.+$|(?<=\bbelow ).+$)`,
    String.raw`(?<folder>\b\d{4}-\d\d-\d\d_\([A-Za-z]+\).*?(?=: moved\b|$))`,
    String.raw`(?<file>(?:\b\d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d|[\w./-]*[\w-])\.(?:jpe?g|png|heic|cr[w23]|arw|dng|mp4|mov|json|tsv|exe|py|ps1|bat|_exif)\b)`,
    String.raw`(?<special>(?<![\w\\])_{2,}[A-Z][A-Z_]*[A-Z](?![\w])|\._exif\b)`,
    String.raw`(?<stage>\b(?:screenshot-grouping|safety-validation|embedded-video-extraction|move-other-images|exiftool-batch|rename-and-sort|grouping[-_]review|[a-z]+(?:-[a-z]+)+(?= \d+[hms]\b| \(\d+%\))))`,
    String.raw`(?<rate>\b[\d,.]+ (?:[KMGT]?B|files|assets)/s\b)`,
    String.raw`(?<size>\b\d[\d,]*(?:\.\d+)? (?:[KMGT]B|B)\b|\b\d[\d,]* byte\(s\))`,
    String.raw`(?<time>(?:<1s|\b\d+h(?: \d+m)?(?: \d+s)?\b|\b\d+m(?: \d+s)?\b|\b\d+s\b)|\bETA\b)`,
    String.raw`(?<percent>\b\d+%)`,
    // counts that want a look, when not zero
    String.raw`(?<bad>\b[1-9][\d,]* (?:left behind|folder\(s\) still unnamed|error\(s\)))`,
    String.raw`(?<number>(?<![\w.])\d+(?:,\d{3})*(?:/\d+(?:,\d{3})*)?(?![\w]|\.\d))`,
  ].join("|"),
  "g",
);

export function tokenizeLine(line) {
  const tokens = [];
  let end = 0;
  for (const match of line.matchAll(TOKENS)) {
    let [type, text] = Object.entries(match.groups).find(([, value]) => value !== undefined);
    if (type === "number" && text === "0") type = "zero";
    if (match.index > end) tokens.push({ type: null, text: line.slice(end, match.index) });
    tokens.push({ type, text });
    end = match.index + text.length;
  }
  if (end < line.length) tokens.push({ type: null, text: line.slice(end) });
  return tokens;
}
