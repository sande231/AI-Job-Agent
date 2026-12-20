# Publishing to GitHub

> **Superseded (2026-12-19).** The work was published differently, with
> the owner's authorization:
> - the unpublished commits were rewritten in a temporary copy, with only the email changed to the GitHub noreply address;
> - the result was pushed as `origin/phase2-ui-redesign` (`e961229`);
> - development continues on `phase2-ui-redesign-sanitized`, and the repository's `user.email` is the noreply address;
> - the original local branch `phase2-ui-redesign` (`3737077`) keeps the university address and must never be pushed;
> - `main` was not changed.
>
> See `docs/SANITIZED_COMMIT_MAP.md`. The plan below is kept as a record.

A plan only (Phase 2G.1). Nothing here has been run: no publication
branch exists, Git settings are unchanged, and nothing has been pushed.

## The situation (checked read-only on 2026-12-16)

- `origin/main` (public) ends at `55ef9ab` and has 13 commits. Their
  author and committer fields hold a personal mailbox address. In 11 of
  them, the same address is also hard-coded in two backend files
  (`backend/main.py`, `backend/services/scheduler_service.py`). It is
  still in those two files on `main` and `origin/main`.
- `phase2-ui-redesign` has 89 commits that are not on GitHub
  (`safety-fixes` is part of it). All 89 have a university address as
  author and as committer, because that is the global `user.email`
  (there is no repository-level setting).
- Commit messages and trailers contain no email address. No tracked
  file in any unpublished commit contains either address. The current
  files of `phase2-ui-redesign` contain neither.
- There are no tags, notes or stashes.

Pushing `phase2-ui-redesign` as it is would publish the university
address in 89 commits.

## 1. Get your GitHub noreply address

1. On github.com, open **Settings → Emails**.
2. Tick **Keep my email addresses private**. GitHub then shows your
   noreply address under that option. It has the form
   `ID+USERNAME@users.noreply.github.com`, where ID is a number.
   Copy it exactly as shown: accounts created before July 2017 may have
   the older form without the number.
3. Optional but useful: tick **Block command line pushes that expose
   my email**. GitHub then refuses a push whose commits use an address
   you keep private, which catches mistakes.

## 2. Recommended plan: one consolidated commit on a new branch

Run these only after reviewing them, with your real noreply address in
place of `NOREPLY`:

```bash
# Start from the public main, on a new branch.
git fetch origin
git switch -c publish/phase-2 origin/main

# Make the files exactly match phase2-ui-redesign (this also removes
# files that branch deleted). Nothing is committed yet.
git read-tree -u --reset phase2-ui-redesign

# Check: no difference from the finished branch.
git diff --cached --stat phase2-ui-redesign      # should print nothing

# One commit with the noreply address as author and committer, for
# this commit only (Git settings stay unchanged).
git -c user.email="NOREPLY" commit -m "Phase 1 and Phase 2: safety fixes, redesigned UI, profile, materials and interviews"

# Verify before pushing.
git log -1 --format='%ae | %ce'                   # both must be NOREPLY
git diff phase2-ui-redesign publish/phase-2 --stat # nothing
git log --format='%ae %ce' origin/main..publish/phase-2   # only NOREPLY
```

Then publish without force. Pick one:

- `git push origin publish/phase-2` and open a pull request into
  `main` on GitHub (lets you review the diff online first), or
- `git push origin publish/phase-2:main`, a plain fast-forward,
  because the new commit's parent is the current `origin/main`.

Afterwards, so future commits in this repository use the noreply
address: `git config --local user.email "NOREPLY"`.

Never merge or push `phase2-ui-redesign` itself, and never merge it into
a branch you publish: that would bring its 89 commits, and the
university address, along. To publish later work, repeat the same
consolidation from that branch.

### Advantages

- Public history is unchanged and nothing is force-pushed. Anyone who
  cloned the repository keeps working.
- The university address is never published.
- `phase2-ui-redesign`, `safety-fixes` and every original commit stay
  untouched on your computer (and in the backup bundles).
- The published files are exactly the finished, tested files. The
  `git diff` checks above prove it before anything is pushed.

### Disadvantages

- GitHub shows one large commit (269 files changed compared with
  `main`) instead of 89 small ones. Blame, bisect and review on GitHub
  are coarser; the detailed history exists only locally.
- The personal mailbox address stays visible in the 13 public commits
  and the 11 file versions. Only a history rewrite with a force push
  could change that, and copies made since publication (forks, caches)
  would keep it anyway.
- The local and public branches no longer share commits after the
  first push, so each later publication has to be consolidated the same
  way.

## Alternative: keep the detailed history

Copy the branch, rewrite the author and committer of the copy's 89
unpublished commits to the noreply address (for example with
`git filter-repo --mailmap` on a fresh clone), check that the files of
its last commit match `phase2-ui-redesign`, and push the copy as a new
branch. Public history is still unchanged and no force push is needed,
because only unpublished commits change. It keeps the detailed history
on GitHub but needs an extra tool and more care. The original branch is
not touched.

## Not recommended

- Pushing `phase2-ui-redesign` directly (publishes the university
  address).
- Rewriting `origin/main` (needs a force push).
- `.mailmap` (it changes what `git log` shows, not what is stored, so
  the address would still be published).
