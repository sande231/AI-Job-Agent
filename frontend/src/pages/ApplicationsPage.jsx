import { useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, Plus, Search, SearchX, X } from "lucide-react";

import {
  DEFAULT_FILTERS,
  DEFAULT_SORT,
  VIEWS,
  filterApplications,
  filtersForLink,
  nextSort,
  paginate,
  planStatusChange,
  sanitizeViewPrefs,
  sortApplications,
  filterPrefsToStore,
  sanitizeFilterPrefs,
} from "../applications";
import AddApplicationDialog from "../components/applications/AddApplicationDialog";
import ApplicationBoard from "../components/applications/ApplicationBoard";
import ApplicationCard from "../components/applications/ApplicationCard";
import ApplicationDetailsDrawer from "../components/applications/ApplicationDetailsDrawer";
import ApplicationFilters from "../components/applications/ApplicationFilters";
import ApplicationSummary from "../components/applications/ApplicationSummary";
import ApplicationTable from "../components/applications/ApplicationTable";
import ApplicationsToolbar from "../components/applications/ApplicationsToolbar";
import MarkAppliedDialog from "../components/applications/MarkAppliedDialog";
import Pagination from "../components/applications/Pagination";
import StatusReviewPanel from "../components/applications/StatusReviewPanel";
import Button from "../components/ui/Button";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";
import { readPref, writePref } from "../localPrefs";
import { recall, remember } from "../pageMemory";
import { canPrepare } from "../preparation";
import { confirmLeave } from "../unsavedChanges";
import { useApplications } from "../useApplications";
import { PHONE_QUERY, useMediaQuery } from "../useMediaQuery";

const PREFS_KEY = "applications.view.v1";
const FILTERS_KEY = "applications.filters.v1";
const DEFAULT_PREFS = { view: "table", sort: DEFAULT_SORT };
const PAGE_VIEWS = VIEWS;
const PHONE_VIEWS = VIEWS.filter((view) => view.id !== "table");
const MESSAGE_ICONS = { success: CheckCircle2, error: AlertTriangle, warning: AlertTriangle, info: Info };

function LoadingState() {
  return (
    <div className="app-loading" role="status" aria-busy="true">
      <span className="sr-only">Loading applications...</span>
      <div className="app-summary" aria-hidden="true">
        {[0, 1, 2, 3, 4, 5].map((key) => (
          <SkeletonBlock key={key} width={112} height={56} radius={12} />
        ))}
      </div>
      <div className="app-table-wrap is-skeleton" aria-hidden="true">
        {[0, 1, 2, 3, 4, 5].map((key) => (
          <div key={key} className="app-skeleton-row">
            <SkeletonBlock width={32} height={32} radius={8} />
            <SkeletonBlock width="18%" height={14} />
            <SkeletonBlock width="30%" height={14} />
            <SkeletonBlock width={48} height={20} radius={999} />
            <SkeletonBlock width={84} height={20} radius={999} />
          </div>
        ))}
      </div>
    </div>
  );
}

// Applications: every tracked application as a table, a board or a list,
// with summary counts, search, filters, sorting and a details drawer.
//
// - Nothing here calls the AI on its own. Loading, searching, filtering,
//   sorting and opening details only read data; the AI runs only from
//   the buttons that say "Uses AI credits".
// - Status changes follow the lifecycle rules (applications.js mirrors
//   the backend; the backend has the last word). Saved/Preparing reach
//   Applied only through "Mark as Applied", which the user confirms.
// - The chosen view, sort and filter choices are kept in the browser
//   (localPrefs); the search text only in memory while the app is open.
function ApplicationsPage({ onViewAnalysis, onNavigate = () => {}, onOpenPreparation = null, link = null }) {
  const data = useApplications();
  const phone = useMediaQuery(PHONE_QUERY);
  const [now] = useState(() => new Date());
  const [prefs, setPrefs] = useState(() => readPref(PREFS_KEY, (value) => sanitizeViewPrefs(value, DEFAULT_PREFS), DEFAULT_PREFS));
  // A link from another page (Dashboard) opens matching filters, which
  // then stay while the app is open; otherwise the last filters return.
  const [filters, setFiltersState] = useState(() => {
    const linked = link ? filtersForLink(link) : null;
    if (linked) return remember("applications:filters", linked);
    const stored = readPref(FILTERS_KEY, sanitizeFilterPrefs, DEFAULT_FILTERS);
    return recall("applications:filters", stored);
  });
  const [page, setPage] = useState(1);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [dialog, setDialog] = useState(null);
  // The open details drawer. "Back" from the full analysis page reopens it.
  const [details, setDetails] = useState(() => {
    const id = recall("applications:reopen", null);
    remember("applications:reopen", null);
    return id ? { id, action: null, n: 0 } : null;
  });

  const setFilters = (next) => {
    setFiltersState(remember("applications:filters", next));
    writePref(FILTERS_KEY, filterPrefsToStore(next));
    setPage(1);
  };

  const savePrefs = (patch) => {
    setPrefs((current) => {
      const next = { ...current, ...patch };
      writePref(PREFS_KEY, next);
      return next;
    });
  };

  const setSort = (sort) => {
    savePrefs({ sort });
    setPage(1);
  };

  // Phones never get a desktop-width table: the list stands in for it.
  const views = phone ? PHONE_VIEWS : PAGE_VIEWS;
  const view = views.some((option) => option.id === prefs.view) ? prefs.view : "list";

  const applications = data.applications;
  const reviewItems = data.review.data?.items || [];
  const reviewIds = new Set(reviewItems.map((item) => item.application_id));
  const visible = sortApplications(filterApplications(applications, filters, { reviewIds, now }), prefs.sort, now);
  const paged = paginate(visible, page);
  const openApplication = details ? applications.find((application) => application.id === details.id) : null;

  // ------------------------------------------------------------ actions

  // "Prepare application" / "Continue preparation" open the preparation
  // workspace (only for Saved / Preparing; it changes nothing by itself).
  // viewOnly: submitted applications open read-only, to see what was saved.
  const openPreparation = (application, fromDrawer = false, viewOnly = false) => {
    if (!onOpenPreparation || (!viewOnly && !canPrepare(application)) || !confirmLeave()) {
      return false;
    }
    onOpenPreparation(application, { fromDrawer });
    return true;
  };

  const openDetails = (application, action = null) => {
    if (action === "prepare" && openPreparation(application)) {
      return;
    }
    setDetails((current) => ({ id: application.id, action, n: (current?.n || 0) + 1 }));
  };

  // Every status change starts here (drawer, menus, board).
  const requestMove = (application, target) => {
    const plan = planStatusChange(application, target);

    if (plan.type === "none") {
      return;
    }

    if (data.isPending(application.id)) {
      data.announce("info", "The last change to this application is still saving.");
      return;
    }

    if (plan.type === "blocked") {
      data.announce("warning", plan.message);
      return;
    }

    if (plan.type === "mark-applied") {
      setDialog({ type: "mark-applied", application, busy: false, error: "" });
      return;
    }

    if (plan.type === "confirm") {
      setDialog({ type: "confirm", application, target, plan, busy: false, error: "" });
      return;
    }

    data.changeStatus(application, target);
  };

  const requestMarkApplied = (application) => requestMove(application, "Applied");

  const requestDelete = (application) => setDialog({ type: "delete", application, busy: false, error: "" });

  const confirmDialog = async (date) => {
    const { type, application, target } = dialog;
    setDialog((current) => ({ ...current, busy: true, error: "" }));

    const result =
      type === "mark-applied"
        ? await data.markApplied(application, date)
        : type === "delete"
          ? await data.remove(application)
          : await data.changeStatus(application, target);

    if (result.ok || result.gone) {
      setDialog(null);
      if (type === "delete") setDetails(null);
      return;
    }

    setDialog((current) =>
      current && { ...current, busy: false, error: result.duplicate ? "Another change to this application is still saving. Try again in a moment." : result.error }
    );
  };

  const viewAnalysis = (application) => {
    // The analysis opens as its own page; unsaved notes are asked about first.
    if (!confirmLeave()) {
      return;
    }

    remember("applications:reopen", application.id);
    onViewAnalysis?.(application);
  };

  const openReview = () => {
    setReviewOpen(true);
    data.loadReview();
  };

  const onSummary = (item, active) => {
    setFilters(active ? { ...filters, statuses: [], submitted: false } : { ...filters, ...item.patch });
  };

  // ------------------------------------------------------------ content

  let content;

  if (data.status === "loading" && applications.length === 0) {
    content = <LoadingState />;
  } else if (data.status === "error") {
    content = (
      <EmptyState
        tone="error"
        icon={AlertCircle}
        title="Could not load your applications"
        description={data.error}
        action={<Button onClick={() => data.refresh({ showLoading: true })}>Try again</Button>}
      />
    );
  } else if (applications.length === 0) {
    content = (
      <EmptyState
        icon={Search}
        title="No applications yet"
        description="Save a job from Discover Jobs, or add one you found elsewhere. It starts as Saved until you mark it as applied."
        action={
          <div className="empty-actions">
            <Button variant="primary" icon={Search} onClick={() => onNavigate("discover")}>
              Discover jobs
            </Button>
            <Button variant="secondary" icon={Plus} onClick={() => setAddOpen(true)}>
              Add application
            </Button>
          </div>
        }
      />
    );
  } else if (visible.length === 0) {
    content = (
      <EmptyState
        icon={SearchX}
        title="No applications match"
        description="Try removing a filter or changing the search."
        action={<Button onClick={() => setFilters({ ...DEFAULT_FILTERS })}>Clear filters</Button>}
      />
    );
  } else {
    const shared = {
      now,
      onOpen: openDetails,
      onMove: requestMove,
      onDelete: requestDelete,
    };

    content = (
      <>
        {view === "board" ? (
          <ApplicationBoard applications={visible} isPending={data.isPending} selectedId={details?.id} {...shared} />
        ) : view === "table" ? (
          <ApplicationTable
            applications={paged.items}
            sort={prefs.sort}
            onSort={(key) => setSort(nextSort(prefs.sort, key))}
            isPending={data.isPending}
            selectedId={details?.id}
            {...shared}
          />
        ) : (
          <ul className="app-list" aria-label="Applications">
            {paged.items.map((application) => (
              <li key={application.id}>
                <ApplicationCard application={application} busy={data.isPending(application.id)} selected={application.id === details?.id} {...shared} />
              </li>
            ))}
          </ul>
        )}
        {view !== "board" && <Pagination {...paged} total={visible.length} onPage={setPage} />}
      </>
    );
  }

  const MessageIcon = data.message ? MESSAGE_ICONS[data.message.tone] || Info : null;
  const showWorkspace = applications.length > 0;

  return (
    <div className="applications-page">
      <h1 className="sr-only">Applications</h1>

      {showWorkspace && <ApplicationSummary applications={applications} filters={filters} onSelect={onSummary} />}

      {showWorkspace && (
        <ApplicationsToolbar
          filters={filters}
          onFiltersChange={setFilters}
          sort={prefs.sort}
          onSortChange={setSort}
          view={view}
          views={views}
          onViewChange={(id) => savePrefs({ view: id })}
          onOpenFilters={() => setFiltersOpen(true)}
          filtersOpen={filtersOpen}
          onReview={openReview}
          reviewCount={data.review.data?.flagged || 0}
          onAdd={() => setAddOpen(true)}
          shown={visible.length}
          total={applications.length}
        />
      )}

      {data.message && (
        <div key={data.message.id} className={`app-message tone-${data.message.tone}`} role={data.message.tone === "error" || data.message.tone === "warning" ? "alert" : "status"}>
          <MessageIcon size={16} aria-hidden="true" />
          <span>{data.message.text}</span>
          <button type="button" className="app-message-close" onClick={() => data.announce(null, "")}>
            <X size={14} aria-hidden="true" />
            <span className="sr-only">Dismiss message</span>
          </button>
        </div>
      )}

      {data.error && applications.length > 0 && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Could not refresh the list: {data.error}
        </p>
      )}

      <div className={`app-content is-${view}`}>{content}</div>

      <ApplicationFilters
        open={filtersOpen}
        onClose={() => setFiltersOpen(false)}
        filters={filters}
        applications={applications}
        onChange={setFilters}
        shown={visible.length}
        reviewAvailable={data.review.status === "ready"}
      />

      <StatusReviewPanel
        open={reviewOpen}
        review={data.review}
        onReload={() => data.loadReview()}
        onClose={() => setReviewOpen(false)}
        onOpenApplication={(id) => {
          setReviewOpen(false);
          const application = applications.find((item) => item.id === id);
          if (application) openDetails(application, "review");
        }}
        onShowInList={() => {
          setReviewOpen(false);
          setFilters({ ...DEFAULT_FILTERS, needsReview: true });
        }}
      />

      {addOpen && <AddApplicationDialog applications={applications} onCreate={data.create} onClose={() => setAddOpen(false)} />}

      {openApplication && (
        <ApplicationDetailsDrawer
          key={`${details.id}-${details.n}`}
          application={openApplication}
          now={now}
          phone={phone}
          busy={data.isPending(openApplication.id)}
          initialAction={details.action}
          reviewItem={reviewItems.find((item) => item.application_id === openApplication.id) || null}
          materials={data.materials[openApplication.id] || null}
          onClose={() => setDetails(null)}
          onRequestMove={requestMove}
          onRequestMarkApplied={requestMarkApplied}
          onRequestDelete={requestDelete}
          onSaveNotes={data.saveNotes}
          onCorrectDate={data.correctDate}
          onScheduleInterview={data.scheduleInterview}
          onGenerateMaterials={data.generateMaterials}
          onViewAnalysis={viewAnalysis}
          onOpenPreparation={onOpenPreparation ? (application, options) => openPreparation(application, true, Boolean(options?.viewOnly)) : null}
          onOpenReview={openReview}
          onNavigate={onNavigate}
        />
      )}

      {dialog?.type === "mark-applied" && (
        <MarkAppliedDialog application={dialog.application} busy={dialog.busy} error={dialog.error} onConfirm={confirmDialog} onCancel={() => setDialog(null)} />
      )}

      <ConfirmDialog
        open={dialog?.type === "confirm"}
        tone={dialog?.plan?.tone || "default"}
        title={dialog?.plan?.title}
        message={dialog?.plan?.message}
        confirmLabel={dialog?.plan?.confirmLabel}
        busy={dialog?.busy}
        error={dialog?.error}
        onConfirm={() => confirmDialog()}
        onCancel={() => setDialog(null)}
      />

      <ConfirmDialog
        open={dialog?.type === "delete"}
        tone="danger"
        title="Delete this application?"
        message={
          dialog?.type === "delete"
            ? `"${dialog.application.title || "Untitled position"}" at ${dialog.application.company || "an unnamed company"} will be removed with its notes, dates and saved preparation materials (cover letters, saved answers, checklist and all their versions) and its interview records (rounds, interview notes, practice questions and answers). This cannot be undone. The saved job analysis is kept.`
            : ""
        }
        confirmLabel="Delete application"
        busy={dialog?.busy}
        error={dialog?.error}
        onConfirm={() => confirmDialog()}
        onCancel={() => setDialog(null)}
      />
    </div>
  );
}

export default ApplicationsPage;
