"""
Phase 4D: what the person sees when they hid some sources.

Hiding is display only. The Phase 4B groups are computed from every saved
posting as before (grouping decisions and matches never change); this
module only leaves the hidden sources' postings out of what is shown:

- an opportunity with another visible source stays shown through a
  visible posting: the person's chosen or the Phase 4B representative
  when it is visible, otherwise the best visible one by the Phase 4B
  order;
- its card counts only visible sources, and nothing of a hidden source
  (name, dates, link, salary) is placed on it;
- an opportunity whose every source is hidden is not shown.

With nothing hidden every answer is the Phase 4B one, unchanged.
Nothing here reads or writes anything but the saved rows it is given.
"""

from services.duplicates import grouping
from services.duplicates.identity import engine_record, provider_of


def source_key_of(job):
    """A saved posting's source: its provider id (see the duplicate identity), or "manual"."""
    return provider_of(job.get("source"), job.get("search_details")) or "manual"


class Visibility:
    def __init__(self, opportunities, hidden):
        self.opportunities = opportunities
        self.hidden = set(hidden or ())
        jobs = opportunities.jobs
        self.key = {job_id: source_key_of(job) for job_id, job in jobs.items()}
        self.any_hidden = bool(self.hidden) and any(key in self.hidden for key in self.key.values())
        self._representatives = {}

    # ------------------------------------------------------------ postings

    def visible(self, job_id):
        return self.key.get(job_id) not in self.hidden

    def visible_jobs(self, jobs):
        return [job for job in jobs if self.visible(job["id"])] if self.any_hidden else list(jobs)

    def hidden_postings(self):
        return sum(1 for key in self.key.values() if key in self.hidden)

    def members(self, job_id):
        members = self.opportunities.members(job_id)
        return [m for m in members if self.visible(m)] if self.any_hidden else members

    def representative(self, job_id):
        """The posting shown for this posting's opportunity, or None when every source is hidden."""
        if not self.any_hidden:
            return self.opportunities.representative(job_id)
        group = self.opportunities.group_id(job_id)
        if group not in self._representatives:
            shown = self.opportunities.representative_of[group]
            if not self.visible(shown):
                visible = self.members(job_id)
                shown = min(visible, key=self._rank) if visible else None
            self._representatives[group] = shown
        return self._representatives[group]

    def _rank(self, job_id):
        from services.duplicates.service import _representative_rank
        o = self.opportunities
        return _representative_rank(engine_record(o.jobs[job_id]), o.result.postings.get(job_id), o.applications)

    def possible_ids(self, job_id):
        ids = self.opportunities.possible_ids(job_id)
        return [i for i in ids if self.visible(i)] if self.any_hidden else ids

    def hidden_members(self, job_id):
        return sum(1 for m in self.opportunities.members(job_id) if not self.visible(m))

    # ------------------------------------------------------------ what each row says

    def info(self, job_id):
        if not self.any_hidden:
            return self.opportunities.info(job_id)
        members = self.members(job_id)
        shown = self.representative(job_id)
        manual = self.opportunities.result.manual_pairs
        return {
            "opportunity_id": shown,
            "representative": shown == job_id,
            "sources": len(members),
            "source_ids": list(members),
            "possible_duplicates": len(self.possible_ids(job_id)),
            "grouped_by_you": any(manual.get(grouping._pair(a, b)) == "same"
                                  for a in members for b in members if a < b),
        }

    def one_per_opportunity(self, jobs):
        """As duplicates.one_per_opportunity, with the visible representative."""
        if not self.any_hidden:
            from services.duplicates.service import one_per_opportunity
            return one_per_opportunity(self.opportunities, jobs)
        chosen = {}
        for job in jobs:
            group = self.opportunities.group_id(job["id"])
            if group not in chosen or self.representative(job["id"]) == job["id"]:
                chosen[group] = job["id"]
        return [job for job in jobs if chosen[self.opportunities.group_id(job["id"])] == job["id"]]

    def summary(self):
        if not self.any_hidden:
            return self.opportunities.summary()
        o = self.opportunities
        groups = {}
        for group_id, members in o.result.groups.items():
            visible = [m for m in members if self.visible(m)]
            if visible:
                groups[group_id] = visible
        to_review = sum(1 for group_id in groups
                        if any(other in groups for other in o.result.possible_links.get(group_id, {})))
        multi = [g for g in groups.values() if len(g) > 1]
        return {
            "postings": sum(len(g) for g in groups.values()),
            "opportunities": len(groups),
            "grouped_opportunities": len(multi),
            "extra_sources": sum(len(g) - 1 for g in multi),
            "opportunities_to_review": to_review,
            "automatic_grouping": o.result.automatic,
        }

    def detail(self, detail, job_id):
        """A posting's duplicate details (duplicates.duplicate_detail) without hidden sources."""
        if not self.any_hidden:
            return detail
        shown = self.representative(job_id)
        sources = [dict(entry, representative=entry["id"] == shown) for entry in detail["sources_detail"]
                   if self.visible(entry["id"]) or entry["id"] == job_id]
        sources.sort(key=lambda entry: (not entry["representative"], entry["id"]))
        possible = [entry for entry in detail["possible"] if self.visible(entry["id"])]
        application = detail.get("application_in_opportunity")
        if application and not (self.visible(application["job_id"]) or application["job_id"] == job_id):
            # The opportunity is in Applications through a hidden source:
            # said without naming that source.
            application = {"job_id": None, "id": application.get("id"), "status": application.get("status")}
        return {
            **detail,
            **self.info(job_id),
            "sources": len(sources),
            "source_ids": [entry["id"] for entry in sources],
            "sources_detail": sources,
            "possible": possible,
            "possible_duplicates": len(possible),
            "application_in_opportunity": application,
            "hidden_sources": self.hidden_members(job_id) - (0 if self.visible(job_id) else 1),
        }

    def review_queue(self, limit=50):
        """duplicates.review_queue over visible postings only."""
        from services.duplicates.service import _source_entry, _why, review_queue
        o = self.opportunities
        if not self.any_hidden:
            return review_queue(o, limit)
        shown = {}
        for group_id, members in o.result.groups.items():
            rep = self.representative(members[0])
            if rep is not None:
                shown[group_id] = rep
        seen, items = set(), []
        for group_id in sorted((g for g in o.result.possible_links if g in shown), key=lambda g: shown[g]):
            for other, reasons in sorted(o.result.possible_links[group_id].items()):
                if other not in shown:
                    continue
                pair = tuple(sorted((group_id, other), key=lambda g: shown[g]))
                if pair in seen:
                    continue
                seen.add(pair)
                first, second = (shown[g] for g in pair)
                items.append({
                    "jobs": [_source_entry(o, first), _source_entry(o, second)],
                    "sources": [len([m for m in o.result.groups[g] if self.visible(m)]) for g in pair],
                    "why": list(reasons)[:4] or _why(o, first, second),
                })
        return {"total": len(items), "items": items[:limit]}
