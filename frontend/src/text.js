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
