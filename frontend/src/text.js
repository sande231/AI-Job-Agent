// Small text helpers shared by the pages.

/**
 * "1 job", "3 jobs", "0 jobs".
 * countLabel(2, "job")                      -> "2 jobs"
 * countLabel(1, "match", "matches")         -> "1 match"
 */
export function countLabel(count, singular, plural = `${singular}s`) {
  const number = Number.isFinite(Number(count)) ? Number(count) : 0;

  return `${number} ${number === 1 ? singular : plural}`;
}

// Bracketed placeholders left in a draft ("[your real result]",
// "[Company Name]"): two or more characters with a letter ("[x]" is a
// checkbox), no line break, not a Markdown
// link ("[text](url)"). Mirrors backend services/claim_guard.py.
export function unresolvedPlaceholders(text) {
  const source = String(text ?? "");
  const found = [];
  for (const match of source.matchAll(/\[(?=[^\]\n]*[A-Za-z])[^[\]\n]{2,80}\]/g)) {
    if (source[match.index + match[0].length] === "(") continue;
    if (!found.includes(match[0])) found.push(match[0]);
  }
  return found;
}
