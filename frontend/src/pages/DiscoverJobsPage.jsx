import { Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { AlertCircle, Copy, Eye, EyeOff, Filter, ListFilter, Radar, SearchX, Sparkles, SkipForward } from "lucide-react";

import { apiRequest, getErrorMessage, isHttpStatus } from "../api";
import DiscoverySummary from "../components/discover/DiscoverySummary";
import DiscoveryTabs from "../components/discover/DiscoveryTabs";
import DiscoveryToolbar from "../components/discover/DiscoveryToolbar";
import { DrawerBoundary } from "../components/discover/DrawerLoader";
import { lazyDrawer } from "../components/discover/drawerLoad";
import FilterDrawer from "../components/discover/FilterDrawer";
import JobDetailsPanel, { JobDetailsSkeleton } from "../components/discover/JobDetailsPanel";
import JobList from "../components/discover/JobList";
import SavedJobDetails from "../components/discover/SavedJobDetails";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";
import {
  DEFAULT_FILTERS,
  OTHER_SAVED_STATUSES,
  RECOMMENDED_STATUSES,
  TABS,
  discoverySummary,
  isSavedTab,
  savedTabForJob,
  effectiveSort,
  filterJobs,
  filterOptions,
  preferenceSummary,
  providerNotes,
  sortJobs,
  sortOptions,
  toListJobs,
} from "../discovery";
import { getDiscoveryState, saveDiscoveryState } from "../discoveryStore";
import { oneCardPerOpportunity, reviewCount } from "../duplicates";
import { isFilteredOut } from "../localMatch";
import { hiddenNote } from "../sources";
import { WIDE_QUERY, useMediaQuery } from "../useMediaQuery";
import { useToday } from "../useToday";
import { planSummary } from "../preferences";
import { countLabel } from "../text";

// The drawers load their code only when opened: local trends (Phase 3F),
// the duplicate review (Phase 4B) and Manage sources (Phase 4D). Phase 4D.1:
// each one that cannot load (offline) or fails while showing says so in a
// small dialog with Close and Try again; the page keeps working
// (DrawerLoader.jsx).
const loadTrends = () => import("../components/discover/JobTrendsDrawer");
const loadReview = () => import("../components/discover/DuplicateReviewDrawer");
const loadSources = () => import("../components/discover/ManageSourcesDrawer");
const DRAWERS = {
  trends: [loadTrends, "Trends"],
  review: [loadReview, "Duplicate review"],
  sources: [loadSources, "Manage sources"],
};
const newDrawers = (keys = Object.keys(DRAWERS)) =>
  Object.fromEntries(keys.map((key) => [key, lazyDrawer(...DRAWERS[key])]));
// Phase 4D: the compact list (one row per job, the fields a card needs);
// a job's full details load when it is opened, as before.
const LIST_PATH = "/discovered-jobs?view=compact";

const SAVED_STATUSES = [...RECOMMENDED_STATUSES, ...OTHER_SAVED_STATUSES];

// The saved jobs Discover Jobs lists, each with the tab it is shown in
// (_tab): its local match decides (Phase 3E, see savedTabForJob). A job
// keeps its tab when it is saved to Applications (it stays visible,
// marked Saved) and moves only when its local match changes.
//
// Phase 4B: one card per opportunity - the posting shown for it; its
// other sources stay saved and are listed in the job's details.
function savedJobs(result) {
  const compact = result.list_contract === "compact-1";
  return oneCardPerOpportunity(result.jobs || [])
    .filter((job) => SAVED_STATUSES.includes(job.status))
    .map((job) => ({ ...job, _tab: savedTabForJob(job), _compact: compact }));
}
const TAB_LABELS = { recommended: "Recommended jobs", other: "Other saved jobs", live: "Live results", skipped: "Skipped jobs" };
const TAB_NAMES = Object.fromEntries(TABS.map((entry) => [entry.id, entry.label]));

function ListSkeleton() {
  return (
    <div className="job-list-scroll" role="status" aria-busy="true">
      <span className="sr-only">Loading jobs...</span>
      {[0, 1, 2, 3, 4].map((key) => (
        <div key={key} className="job-row is-skeleton" aria-hidden="true">
          <SkeletonBlock width={40} height={40} radius={10} />
          <div className="skeleton-stack" style={{ flex: 1 }}>
            <SkeletonBlock width="70%" height={14} />
            <SkeletonBlock width="45%" height={12} />
            <SkeletonBlock width="55%" height={12} />
          </div>
        </div>
      ))}
    </div>
  );
}

// Scroll the list (only the list) so a row is fully visible.
function revealRow(container, key) {
  const row = container?.querySelector(`[data-job-key="${CSS.escape(key)}"]`);

  if (!row) {
    return;
  }

  const top = row.getBoundingClientRect().top - container.getBoundingClientRect().top + container.scrollTop;
  const bottom = top + row.offsetHeight;

  if (top < container.scrollTop) {
    container.scrollTop = Math.max(top - 8, 0);
  } else if (bottom > container.scrollTop + container.clientHeight) {
    container.scrollTop = bottom - container.clientHeight + 8;
  }
}

// Discover Jobs: live search actions, the job list (Recommended / Live
// Results / Skipped) with local search, filters and sorting, and the
// selected job's details. Searching, filtering, sorting and opening a
// job never call the AI; only "Discover & Analyze" and the details
// panel's optional AI career insights (after asking) do, and both say so.
function DiscoverJobsPage({ onNavigate = () => {}, onOpenInterviewPrep }) {
  // Where the user left this page (see discoveryStore.js).
  const [initial] = useState(getDiscoveryState);

  const [tab, setTab] = useState(initial.tab);
  const [filtersByTab, setFiltersByTab] = useState(initial.filters);
  const [trendsOpen, setTrendsOpen] = useState(false);
  const [sortByTab, setSortByTab] = useState(initial.sort);
  const [selectedByTab, setSelectedByTab] = useState(initial.selected);
  const [mobileView, setMobileView] = useState(initial.mobileView);
  const [recommended, setRecommended] = useState({ status: "loading", jobs: [], error: "", duplicates: null, visibility: null });
  const [reviewOpen, setReviewOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  // A new lazy component on retry or on closing, so a failed load is tried again.
  const [drawers, setDrawers] = useState(() => newDrawers());
  const reloadDrawer = useCallback((key) => setDrawers((current) => ({ ...current, ...newDrawers([key]) })), []);
  // Phase 4D.1: the button that opened a drawer gets focus back when it
  // closes, even after "Try again" replaced the message the drawer showed
  // (that message's own focus return would point at a removed button).
  const drawerOpener = useRef(null);
  const openDrawer = (setOpen) => {
    drawerOpener.current = document.activeElement;
    setOpen(true);
  };
  const closeDrawer = (setOpen, key) => {
    setOpen(false);
    reloadDrawer(key);
    requestAnimationFrame(() => {
      const opener = drawerOpener.current;
      const lost = !document.activeElement || document.activeElement === document.body;
      if (lost && opener?.isConnected) opener.focus();
    });
  };
  const { trends: TrendsDrawer, review: ReviewDrawer, sources: SourcesDrawer } = drawers;
  const [detailVersion, setDetailVersion] = useState(0);
  // The last duplicate decision taken in the details ({ jobId, text, actionId }):
  // kept here so its message and Undo grouping survive the reload that follows.
  const [duplicateDone, setDuplicateDone] = useState(null);
  const [live, setLive] = useState({ jobs: initial.liveJobs, search: initial.liveSearch });
  const [skipped, setSkipped] = useState(initial.skippedJobs);
  const [lastRun, setLastRun] = useState(initial.lastRun);
  const [preferences, setPreferences] = useState(null);
  const [busy, setBusy] = useState(null);
  const [runError, setRunError] = useState({ message: "", retry: null });
  const [notice, setNotice] = useState("");
  // The same "moved to another tab" notice, for the details view on
  // narrow screens (where the page summary is hidden).
  const [moved, setMoved] = useState({ key: "", text: "" });
  const [filtersOpen, setFiltersOpen] = useState(false);
  // Phase 4C.1: cards count posting days from today. Phase 4D: one shared
  // "today" for the cards and the open details (useToday.js): it moves at
  // the reader's midnight or the UTC midnight, and when the page is seen
  // again after sleep or a background tab. One timer, no network.
  const now = useToday();

  const listRef = useRef(null);
  const detailRef = useRef(null);
  const restored = useRef(false);
  const viewChanged = useRef(false);
  const windowScroll = useRef(initial.windowScroll);

  // ------------------------------------------------------------ loading

  const loadRecommended = useCallback(async () => {
    try {
      const result = await apiRequest(LIST_PATH);
      const jobs = savedJobs(result);
      setRecommended({ status: "ready", jobs, error: "", duplicates: result.duplicate_summary || null, visibility: result.visibility || null });
      return jobs;
    } catch (error) {
      setRecommended((current) => ({ ...current, status: "error", error: getErrorMessage(error) }));
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    apiRequest(LIST_PATH)
      .then((result) => {
        if (!cancelled) {
          setRecommended({
            status: "ready",
            jobs: savedJobs(result),
            error: "",
            duplicates: result.duplicate_summary || null,
            visibility: result.visibility || null,
          });
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setRecommended({ status: "error", jobs: [], error: getErrorMessage(error) });
        }
      });

    apiRequest("/profile")
      .then((profile) => {
        if (!cancelled) setPreferences(preferenceSummary(profile));
      })
      .catch((error) => {
        // 404 = no profile yet (so no preferences); otherwise unknown.
        if (!cancelled) setPreferences(isHttpStatus(error, 404) ? [] : "error");
      });

    return () => {
      cancelled = true;
    };
  }, []);

  // ------------------------------------------------------------ state kept between visits

  useEffect(() => {
    saveDiscoveryState({
      tab,
      filters: filtersByTab,
      sort: sortByTab,
      selected: selectedByTab,
      mobileView,
      liveJobs: live.jobs,
      liveSearch: live.search,
      skippedJobs: skipped,
      lastRun,
    });
  }, [tab, filtersByTab, sortByTab, selectedByTab, mobileView, live, skipped, lastRun]);

  useEffect(
    () => () => {
      saveDiscoveryState({ windowScroll: mobileView === "list" ? window.scrollY : windowScroll.current });
    },
    [mobileView]
  );

  // Back on this page: put the list where it was once the jobs are shown.
  useLayoutEffect(() => {
    if (restored.current || recommended.status === "loading") {
      return;
    }

    restored.current = true;

    if (listRef.current) {
      listRef.current.scrollTop = initial.listScroll || 0;
    }

    window.scrollTo(0, initial.windowScroll || 0);
  }, [recommended.status, initial]);

  // ------------------------------------------------------------ derived lists

  // recommended.jobs holds every saved job with a system status; the two
  // saved tabs split them by status (services/match_policy.py).
  const lists = {
    recommended: toListJobs(recommended.jobs.filter((job) => job._tab === "recommended"), "recommended"),
    other: toListJobs(recommended.jobs.filter((job) => job._tab === "other"), "other"),
    live: toListJobs(live.jobs, "live"),
    skipped: toListJobs(skipped, "skipped"),
  };
  const counts = {
    recommended: recommended.status === "ready" ? lists.recommended.length : null,
    other: recommended.status === "ready" ? lists.other.length : null,
    live: Array.isArray(live.jobs) ? live.jobs.length : null,
    skipped: Array.isArray(skipped) ? skipped.length : null,
  };

  const all = lists[tab];
  const filters = filtersByTab[tab] || DEFAULT_FILTERS;
  const options = filterOptions(all);
  const sorts = sortOptions(all, tab);
  const sort = effectiveSort(sortByTab[tab], tab, all);
  const visible = sortJobs(filterJobs(all, filters), sort);
  const remembered = selectedByTab[tab];
  const selected = visible.find((job) => job.key === remembered) || visible[0] || null;

  // While a run is in progress the lists still show the earlier results.
  const staleNote =
    (busy === "discover" && tab !== "live") || (busy === "preview" && tab === "live" && Array.isArray(live.jobs))
      ? "Previous results - updating"
      : "";

  // Wide screens: the selected job is always in view in the list - when
  // the page is restored, and when a phone/tablet layout becomes wide.
  // (Not on a click: selecting a job never moves the list.)
  const wide = useMediaQuery(WIDE_QUERY);
  const preferencesLoaded = preferences !== null;
  const selectedKeyRef = useRef(null);
  const currentKey = selected?.key ?? null;

  useLayoutEffect(() => {
    selectedKeyRef.current = currentKey;
  });

  useLayoutEffect(() => {
    if (wide && restored.current && selectedKeyRef.current) {
      revealRow(listRef.current, selectedKeyRef.current);
    }
    // Again once the preferences above the list have loaded: they change
    // the list's height.
  }, [wide, recommended.status, preferencesLoaded]);

  // A new job starts at the top of the details panel.
  useEffect(() => {
    if (detailRef.current) {
      detailRef.current.scrollTop = 0;
    }
  }, [selected?.key]);

  // ------------------------------------------------------------ handlers

  const setFilters = (next) => setFiltersByTab((current) => ({ ...current, [tab]: next }));
  const setSort = (next) => setSortByTab((current) => ({ ...current, [tab]: next }));

  const select = (job) => {
    setSelectedByTab((current) => ({ ...current, [job.tab]: job.key }));

    if (mobileView === "list") {
      windowScroll.current = window.scrollY;
    }

    viewChanged.current = mobileView === "list";
    setMobileView("detail");
  };

  const backToResults = () => {
    viewChanged.current = true;
    setMobileView("list");
  };

  // Phones: the list comes back where it was, and keyboard / screen
  // reader focus follows the view (the row that had focus is hidden
  // while the details are shown).
  useLayoutEffect(() => {
    const narrow = window.matchMedia?.("(max-width: 1199px)").matches;

    if (mobileView === "list") {
      window.scrollTo(0, windowScroll.current || 0);
    } else if (narrow) {
      window.scrollTo(0, 0);
    }

    if (!narrow || !viewChanged.current) {
      return;
    }

    viewChanged.current = false;

    if (mobileView === "detail") {
      detailRef.current?.focus({ preventScroll: true });
    } else {
      listRef.current?.querySelector('[aria-current="true"]')?.focus({ preventScroll: true });
    }
  }, [mobileView]);

  const changeTab = (next) => {
    setTab(next);
    setMobileView("list");
  };

  const replaceJob = (updated) => {
    const previous = recommended.jobs.find((job) => job.id === updated.id);
    const from = previous?._tab;
    const to = savedTabForJob({ ...previous, ...updated });

    setRecommended((current) => ({
      ...current,
      // Phase 4D: a compact row becomes a full one once its details are read.
      jobs: current.jobs.map((job) =>
        job.id === updated.id
          ? { ...job, ...updated, _tab: to || job._tab, _compact: Boolean(job._compact) && !("description" in updated) }
          : job,
      ),
    }));

    // A changed local match can move a job between the saved tabs (an AI
    // reanalysis never does): follow it there and say so.
    if (from && to && from !== to) {
      const key = `job-${updated.id}`;
      setTab(to);
      setSelectedByTab((current) => ({ ...current, [to]: key }));
      setFiltersByTab((current) => ({ ...current, [to]: DEFAULT_FILTERS }));
      const label = updated.local_match?.label_text;
      const text = `“${updated.title || "This job"}” ${label ? `is now “${label}”` : "changed"} and moved to ${TAB_NAMES[to]}. Nothing else changed.`;
      setNotice(text);
      setMoved({ key, text });
    }
  };

  const removeJob = (removed) => {
    setRecommended((current) => ({ ...current, jobs: current.jobs.filter((job) => job.id !== removed.id) }));
  };

  // Phase 3F (Decision 2): jobs left out by a strict preference or an
  // excluded keyword are kept under Other saved; one step shows them.
  const viewFilteredOut = () => {
    setTab("other");
    setMobileView("list");
    setFiltersByTab((current) => ({ ...current, other: { ...DEFAULT_FILTERS, excluded: "only" } }));
  };

  const openSaved = (id) => {
    const key = `job-${id}`;
    const target = recommended.jobs.find((job) => job.id === id)?._tab || "recommended";
    setTab(target);
    setSelectedByTab((current) => ({ ...current, [target]: key }));
    setFiltersByTab((current) => ({ ...current, [target]: DEFAULT_FILTERS }));
  };

  // Phase 4B: after a duplicate decision the cards change; show the job
  // that now stands for the opportunity, with fresh details.
  const duplicatesChanged = async (id, done = null) => {
    setDuplicateDone(done ? { ...done, jobId: id } : null);
    const jobs = await loadRecommended();
    setDetailVersion((value) => value + 1);
    const target = jobs?.find((job) => job.id === id);
    if (target) {
      setTab(target._tab);
      setSelectedByTab((current) => ({ ...current, [target._tab]: `job-${id}` }));
    }
  };

  const previewLiveJobs = async () => {
    setBusy("preview");
    setRunError({ message: "", retry: null });
    setNotice("");

    try {
      const result = await apiRequest("/jobs/live-preview");
      const search = result.search;
      const searched = search ? ` for "${search.keyword}"${search.where ? ` in ${search.where}` : ""}` : "";

      setLive({ jobs: result.jobs || [], search: search || null });
      setTab("live");
      setMobileView("list");
      // Phase 4A: an incomplete answer or left-out results are said, not hidden.
      const notes = providerNotes(result);
      setNotice(
        [`${countLabel(result.total_jobs ?? (result.jobs || []).length, "live job")} retrieved${searched}. Preview only - nothing analyzed or saved.`, ...notes].join(" ")
      );
    } catch (error) {
      setRunError({ message: getErrorMessage(error), retry: "preview" });
    } finally {
      setBusy(null);
    }
  };

  // Phase 4D: the way back when every source is hidden.
  const restoreAllSources = async () => {
    try {
      await apiRequest("/sources/restore-all", { method: "POST" });
      setNotice("Every source is shown again.");
      await loadRecommended();
      setDetailVersion((value) => value + 1);
    } catch (error) {
      setNotice(`Could not show the sources again: ${getErrorMessage(error)}`);
    }
  };

  const discoverAndAnalyze = async () => {
    setBusy("discover");
    setRunError({ message: "", retry: null });
    setNotice("");

    try {
      const result = await apiRequest("/jobs/live-discover-and-save", { method: "POST" });

      setSkipped(result.skipped_jobs || []);
      setLastRun({ summary: discoverySummary(result), planText: planSummary(result.search_plan) });
      setTab("recommended");
      setMobileView("list");
      await loadRecommended();
    } catch (error) {
      setRunError({ message: getErrorMessage(error), retry: "discover" });
    } finally {
      setBusy(null);
    }
  };

  const retry = runError.retry === "preview" ? previewLiveJobs : runError.retry === "discover" ? discoverAndAnalyze : null;

  // ------------------------------------------------------------ list content

  let listContent;

  if (isSavedTab(tab) && recommended.status === "loading") {
    listContent = <ListSkeleton />;
  } else if (isSavedTab(tab) && recommended.status === "error") {
    listContent = (
      <EmptyState
        tone="error"
        icon={AlertCircle}
        title="Unable to load recommended jobs"
        description={recommended.error}
        action={
          <Button variant="primary" onClick={loadRecommended}>
            Try Again
          </Button>
        }
      />
    );
  } else if (isSavedTab(tab) && recommended.visibility?.all_hidden) {
    // Phase 4D: every source is hidden - say so, and how to undo it.
    listContent = (
      <EmptyState
        icon={EyeOff}
        title="Every source is hidden"
        description="Your saved jobs are all kept, but each comes from a source you hid. Applications are not affected."
        action={
          <span className="empty-actions">
            <Button variant="primary" icon={Eye} onClick={restoreAllSources}>
              Show all sources
            </Button>
            <Button variant="secondary" onClick={() => openDrawer(setSourcesOpen)}>
              Manage sources
            </Button>
          </span>
        }
      />
    );
  } else if (all.length === 0) {
    listContent = {
      recommended: (
        <EmptyState
          icon={Sparkles}
          title="No recommended jobs yet"
          description="“Find & Save Jobs” searches live listings and saves new jobs. Each one is compared with your profile on this server by fixed rules - no AI, no credits. Jobs marked Strong, Good or Worth reviewing appear here."
        />
      ),
      other: (
        <EmptyState
          icon={ListFilter}
          title="No other saved jobs"
          description="Saved jobs that are not recommended appear here: Limited alignment, Not enough information, and jobs filtered out by a strict preference or a keyword you excluded. Nothing is deleted - every job can still be opened and saved."
        />
      ),
      live: (
        <EmptyState
          icon={Radar}
          title={live.jobs === null ? "No live preview yet" : "No live listings found"}
          description={
            live.jobs === null
              ? "“Preview Live Jobs” shows current listings for your search preferences. It only searches the job board - no AI is used."
              : "The job board returned no listings for this search. Try other preferences on your Profile."
          }
          action={
            <Button variant="secondary" icon={Radar} onClick={previewLiveJobs} disabled={Boolean(busy)}>
              Preview Live Jobs
            </Button>
          }
        />
      ),
      skipped: (
        <EmptyState
          icon={SkipForward}
          title={skipped === null ? "No discovery run yet" : "Nothing was skipped"}
          description={
            skipped === null
              ? "Jobs that “Find & Save Jobs” does not save again - jobs already saved - are listed here with the reason."
              : "Every job found in the last run was saved."
          }
        />
      ),
    }[tab];
  } else if (visible.length === 0) {
    listContent = (
      <EmptyState
        icon={SearchX}
        title="No jobs match these filters"
        description="Try removing a filter or changing the search."
        action={
          <Button variant="secondary" onClick={() => setFilters(DEFAULT_FILTERS)}>
            Clear filters
          </Button>
        }
      />
    );
  } else {
    listContent = (
      <JobList
        ref={listRef}
        jobs={visible}
        selectedKey={selected?.key}
        onSelect={select}
        label={TAB_LABELS[tab]}
        now={now}
        onScroll={(event) => saveDiscoveryState({ listScroll: event.currentTarget.scrollTop })}
      />
    );
  }

  // ------------------------------------------------------------ details

  let details = null;

  if (isSavedTab(selected?.tab)) {
    details = (
      <SavedJobDetails
        key={`${selected.key}-${detailVersion}`}
        job={selected.raw}
        onUpdated={replaceJob}
        onSaved={replaceJob}
        onRemoved={removeJob}
        onViewApplication={() => onNavigate("applications")}
        onBack={backToResults}
        backLabel="Back to results"
        onEditPreferences={() => onNavigate("profile")}
        onOpenInterviews={onOpenInterviewPrep}
        onDuplicatesChanged={duplicatesChanged}
        duplicateDone={duplicateDone}
      />
    );
  } else if (selected) {
    details = (
      <JobDetailsPanel
        key={selected.key}
        job={selected.raw}
        tab={selected.tab}
        onBack={backToResults}
        backLabel="Back to results"
        onEditPreferences={() => onNavigate("profile")}
        onOpenSaved={openSaved}
      />
    );
  }

  const showWorkspace = !(isSavedTab(tab) && recommended.status !== "ready") && all.length > 0;
  const filteredOutCount = lists.other.filter((job) => isFilteredOut(job.match)).length;
  const toReview = recommended.status === "ready" ? reviewCount(recommended.duplicates) : 0;
  const hiddenText = recommended.status === "ready" ? hiddenNote(recommended.visibility) : "";

  return (
    <div className={`discover-page is-${mobileView}`}>
      <DiscoverySummary
        preferences={preferences}
        onEditPreferences={() => onNavigate("profile")}
        onOpenTrends={() => openDrawer(setTrendsOpen)}
        onOpenSources={() => openDrawer(setSourcesOpen)}
        onPreview={previewLiveJobs}
        onDiscover={discoverAndAnalyze}
        previewing={busy === "preview"}
        discovering={busy === "discover"}
        error={runError.message}
        onRetry={retry}
        lastRun={lastRun?.summary}
        planText={lastRun?.planText}
        onDismissRun={() => setLastRun(null)}
        notice={notice}
      />

      <div className={`discover-workspace${showWorkspace ? "" : " is-empty"}`}>
        <div className="discover-list-pane">
          <DiscoveryTabs active={tab} counts={counts} onChange={changeTab} />
          {tab === "recommended" && recommended.status === "ready" && filteredOutCount > 0 && (
            <div className="filtered-out-note" role="note">
              <Filter size={15} aria-hidden="true" />
              <span>
                {countLabel(filteredOutCount, "saved job is", "saved jobs are")} filtered out by a strict preference or an excluded keyword -
                kept, not deleted.
              </span>
              <span className="filtered-out-actions">
                <Button size="sm" variant="ghost" onClick={viewFilteredOut}>
                  View filtered-out jobs
                </Button>
                <Button size="sm" variant="ghost" onClick={() => onNavigate("profile")}>
                  Change preferences
                </Button>
              </span>
            </div>
          )}
          {isSavedTab(tab) && hiddenText && !recommended.visibility?.all_hidden && (
            <div className="filtered-out-note sources-hidden-note" role="note">
              <EyeOff size={15} aria-hidden="true" />
              <span>{hiddenText}</span>
              <span className="filtered-out-actions">
                <Button size="sm" variant="ghost" onClick={() => openDrawer(setSourcesOpen)}>
                  Manage sources
                </Button>
              </span>
            </div>
          )}
          {isSavedTab(tab) && toReview > 0 && (
            <div className="filtered-out-note dup-review-note" role="note">
              <Copy size={15} aria-hidden="true" />
              <span>
                {countLabel(toReview, "saved job has", "saved jobs have")} possible duplicates - not grouped until you decide.
              </span>
              <span className="filtered-out-actions">
                <Button size="sm" variant="ghost" onClick={() => openDrawer(setReviewOpen)}>
                  Review possible duplicates
                </Button>
              </span>
            </div>
          )}
          {all.length > 0 && (
            <DiscoveryToolbar
              filters={filters}
              onFiltersChange={setFilters}
              sort={sort}
              sortOptions={sorts}
              onSortChange={setSort}
              onOpenFilters={() => setFiltersOpen(true)}
              filtersOpen={filtersOpen}
              shown={visible.length}
              total={all.length}
              staleNote={staleNote}
            />
          )}
          <div id="discovery-results" className="discover-results" role="tabpanel" aria-labelledby={`discovery-tab-${tab}`}>
            {listContent}
          </div>
        </div>

        <div className="discover-detail-pane" ref={detailRef} tabIndex={-1} aria-label="Job details">
          {moved.text && moved.key === selected?.key && (
            <p className="detail-notice tone-info discover-move-notice" role="status">
              {moved.text}
            </p>
          )}
          {details || (isSavedTab(tab) && recommended.status === "loading" ? (
            <JobDetailsSkeleton />
          ) : (
            <EmptyState
              icon={ListFilter}
              title={visible.length ? "Select a job" : "No job selected"}
              description={
                visible.length
                  ? "Choose a job from the list to see its details and analysis."
                  : "Job details and analysis appear here when the list has jobs."
              }
            />
          ))}
        </div>
      </div>

      <FilterDrawer
        open={filtersOpen}
        onClose={() => setFiltersOpen(false)}
        filters={filters}
        options={options}
        onChange={setFilters}
        shown={visible.length}
      />
      {reviewOpen && (
        <DrawerBoundary
          name="Duplicate review"
          onClose={() => closeDrawer(setReviewOpen, "review")}
          onRetry={() => reloadDrawer("review")}
        >
          <Suspense fallback={null}>
            <ReviewDrawer
              open={reviewOpen}
              onClose={() => closeDrawer(setReviewOpen, "review")}
              onRetry={() => reloadDrawer("review")}
              onChanged={() => {
                loadRecommended();
                setDetailVersion((value) => value + 1);
              }}
            />
          </Suspense>
        </DrawerBoundary>
      )}
      {sourcesOpen && (
        <DrawerBoundary
          name="Manage sources"
          onClose={() => closeDrawer(setSourcesOpen, "sources")}
          onRetry={() => reloadDrawer("sources")}
        >
          <Suspense fallback={null}>
            <SourcesDrawer
              open={sourcesOpen}
              onClose={() => closeDrawer(setSourcesOpen, "sources")}
              onRetry={() => reloadDrawer("sources")}
              onChanged={() => {
                loadRecommended();
                setDetailVersion((value) => value + 1);
              }}
            />
          </Suspense>
        </DrawerBoundary>
      )}
      {trendsOpen && (
        <DrawerBoundary
          name="Trends"
          onClose={() => closeDrawer(setTrendsOpen, "trends")}
          onRetry={() => reloadDrawer("trends")}
        >
          <Suspense fallback={null}>
            <TrendsDrawer
              open={trendsOpen}
              onClose={() => closeDrawer(setTrendsOpen, "trends")}
              onRetry={() => reloadDrawer("trends")}
              currentIds={isSavedTab(tab) ? visible.map((job) => job.id).filter((id) => id !== null && id !== undefined) : []}
              currentLabel={isSavedTab(tab) ? `The jobs listed now (${TAB_NAMES[tab]})` : "The jobs listed now (saved tabs only)"}
              careerAreas={filterOptions(recommended.jobs.length ? toListJobs(recommended.jobs, "recommended") : []).careerAreas.map((entry) => entry.value)}
            />
          </Suspense>
        </DrawerBoundary>
      )}
    </div>
  );
}

export default DiscoverJobsPage;
