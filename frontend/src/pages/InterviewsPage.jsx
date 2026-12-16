import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CalendarPlus, CalendarRange, CheckCircle2, Info, RefreshCw, SearchX, X } from "lucide-react";

import {
  DEFAULT_FILTERS,
  EMPTY_FORM,
  SORTS,
  buildItems,
  dayKey,
  filterItems,
  formFromApplicationDate,
  formFromRound,
  localZone,
  monthStart,
  parseDayKey,
  sanitizeFilters,
  sanitizeView,
} from "../interviews";
import { readPref, writePref, oneOf } from "../localPrefs";
import { recall, remember } from "../pageMemory";
import { useInterviews } from "../useInterviews";
import { PHONE_QUERY, useMediaQuery } from "../useMediaQuery";
import InterviewCalendar from "../components/interviews/InterviewCalendar";
import InterviewDrawer from "../components/interviews/InterviewDrawer";
import InterviewFilters from "../components/interviews/InterviewFilters";
import InterviewList from "../components/interviews/InterviewList";
import InterviewSummary from "../components/interviews/InterviewSummary";
import InterviewsToolbar from "../components/interviews/InterviewsToolbar";
import ScheduleDialog from "../components/interviews/ScheduleDialog";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";

const PREFS_KEY = "interviews.view.v1";
const FILTERS_KEY = "interviews.filters.v1";
const SORT_IDS = SORTS.map((sort) => sort.id);
const MESSAGE_ICONS = { success: CheckCircle2, error: AlertTriangle, warning: AlertTriangle, info: Info };

function LoadingState() {
  return (
    <div className="iv-loading" role="status" aria-busy="true">
      <span className="sr-only">Loading interviews...</span>
      <div className="app-summary" aria-hidden="true">
        {[0, 1, 2, 3, 4].map((key) => (
          <SkeletonBlock key={key} width={128} height={56} radius={12} />
        ))}
      </div>
      <SkeletonBlock height={40} radius={10} />
      <div className="iv-skeleton-grid" aria-hidden="true">
        <SkeletonBlock height={420} radius={12} />
        <div className="iv-skeleton-agenda">
          {[0, 1, 2].map((key) => (
            <SkeletonBlock key={key} height={96} radius={12} />
          ))}
        </div>
      </div>
    </div>
  );
}

// The minute clock: relative times ("in 20 minutes") and the grouping
// (Today / Past) stay right while the page is open.
function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60 * 1000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

// Interviews: summary counts, search and filters, a month calendar with
// the selected day's agenda, a grouped list, details, and scheduling.
// - Only stored data is shown; dates without a time never get one.
// - Interviews are scheduled only for submitted applications; a status
//   change is explained and confirmed first.
// - Past interviews are never completed automatically.
// - Nothing here sends email, creates calendar events or calls the AI.
// - View, sort and filter choices are kept in the browser (localPrefs);
//   search text only in memory. Interview details are never stored there.
function InterviewsPage({ onOpenPreparation = () => {}, onNavigate = () => {} }) {
  const data = useInterviews();
  const phone = useMediaQuery(PHONE_QUERY);
  const now = useNow();
  const zone = localZone();

  const [prefs, setPrefs] = useState(() =>
    readPref(PREFS_KEY, (value) => ({ view: typeof value?.view === "string" ? value.view : "", sort: oneOf(value?.sort, SORT_IDS, "soonest") }), { view: "", sort: "soonest" })
  );
  const [filters, setFiltersState] = useState(() => recall("interviews:filters", readPref(FILTERS_KEY, sanitizeFilters, DEFAULT_FILTERS)));
  const [month, setMonth] = useState(() => monthStart(parseDayKey(recall("interviews:day", "")) || new Date()));
  const [selected, setSelected] = useState(() => recall("interviews:day", dayKey(new Date())));
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [openKey, setOpenKey] = useState(null);
  const [dialog, setDialog] = useState(null);

  const view = sanitizeView(prefs.view, phone);
  const setFilters = (next) => {
    setFiltersState(remember("interviews:filters", next));
    const { types, states, prep, showCancelled } = next;
    writePref(FILTERS_KEY, { types, states, prep, showCancelled });
  };
  const savePrefs = (patch) =>
    setPrefs((current) => {
      const next = { ...current, ...patch };
      writePref(PREFS_KEY, next);
      return next;
    });
  const select = (key) => setSelected(remember("interviews:day", key));

  const items = useMemo(() => buildItems(data.data, { zone }), [data.data, zone]);
  const visible = filterItems(items, filters, now);
  const counted = items.filter((item) => item.state !== "cancelled" || filters.showCancelled || filters.states.includes("cancelled")).length;
  const openItem = openKey ? items.find((item) => item.key === openKey) || null : null;
  const schedulable = data.data?.schedulable || [];
  const isBusy = (item) => data.isPending(`app-${item.application.id}`) || (item.round ? data.isPending(`round-${item.round.id}`) : false);

  // If the open interview disappears (deleted elsewhere), openItem is
  // null and the drawer is simply not shown.

  const openPrep = (item, section = "overview") => onOpenPreparation({ id: item.application.id }, { section, roundId: item.round?.id || null });

  const scheduleNew = () => setDialog({ mode: "create", initial: { ...EMPTY_FORM, date: phone ? "" : selected >= dayKey(now) ? selected : "" } });
  const addDetails = (item) => setDialog({ mode: "details", application: item.application, initial: formFromApplicationDate(item.application) });
  const addRound = addDetails;
  const edit = (item) => setDialog({ mode: "edit", round: item.round, application: item.application, initial: formFromRound(item.round, item.application.id) });

  const onAction = (item, action) => {
    if (action.kind === "prepare") openPrep(item, "overview");
    else if (action.kind === "notes") openPrep(item, "notes");
    else if (action.kind === "schedule" && item.round) edit(item);
    else if (action.kind === "schedule") addDetails(item);
    else if (action.kind === "edit") edit(item);
    else if (action.kind === "add-round") setOpenKey(item.key);
    else if (action.kind === "add-details") addDetails(item);
    else setOpenKey(item.key); // outcome is recorded from the details
  };

  const submitDialog = async (body, chosenId) => {
    if (dialog.mode === "edit") return data.updateRound(dialog.round, body, "Interview updated. Nobody was notified.");
    const applicationId = dialog.mode === "create" ? Number(chosenId) : dialog.application.id;
    if (!applicationId) return { ok: false, error: "Choose the application this interview is for.", code: "" };
    return data.createRound(applicationId, body);
  };

  let content;
  if (data.status === "loading" && !data.data) {
    content = <LoadingState />;
  } else if (data.status === "error" && !data.data) {
    content = (
      <EmptyState
        tone="error"
        icon={AlertTriangle}
        title="Interviews could not be loaded"
        description={`${data.error} Nothing was changed.`}
        action={
          <Button variant="primary" icon={RefreshCw} onClick={() => data.reload({ showLoading: true })}>
            Try again
          </Button>
        }
      />
    );
  } else if (items.length === 0) {
    content = (
      <EmptyState
        icon={CalendarRange}
        title="No interviews yet"
        description={
          schedulable.length
            ? "When an employer invites you to interview, schedule it here to keep the date, details, preparation and outcome together."
            : "Interviews can be scheduled for applications you have submitted. Mark an application as applied on the Applications page first."
        }
        action={
          schedulable.length ? (
            <Button variant="primary" icon={CalendarPlus} onClick={scheduleNew}>
              Schedule interview
            </Button>
          ) : (
            <Button variant="secondary" onClick={() => onNavigate("applications")}>
              Go to Applications
            </Button>
          )
        }
      />
    );
  } else if (visible.length === 0) {
    content = (
      <EmptyState
        icon={SearchX}
        title="No interviews match"
        description="Change the search or filters to see more."
        action={
          <Button variant="secondary" onClick={() => setFilters({ ...DEFAULT_FILTERS })}>
            Clear filters
          </Button>
        }
      />
    );
  } else if (view === "calendar") {
    content = (
      <InterviewCalendar
        items={visible}
        month={month}
        onMonthChange={setMonth}
        selected={selected}
        onSelect={select}
        now={now}
        onOpen={(item) => setOpenKey(item.key)}
        onAction={onAction}
        isBusy={isBusy}
        phone={phone}
      />
    );
  } else {
    content = <InterviewList items={visible} sort={prefs.sort} now={now} onOpen={(item) => setOpenKey(item.key)} onAction={onAction} isBusy={isBusy} />;
  }

  const MessageIcon = data.message ? MESSAGE_ICONS[data.message.tone] || Info : null;
  const showWorkspace = data.data && items.length > 0;

  return (
    <div className="interviews-page">
      <h1 className="sr-only">Interviews</h1>

      {showWorkspace && <InterviewSummary items={items} active={filters.summary} now={now} onSelect={(summary) => setFilters({ ...filters, summary })} />}

      {showWorkspace && (
        <InterviewsToolbar
          filters={filters}
          onFiltersChange={setFilters}
          sort={prefs.sort}
          onSortChange={(sort) => savePrefs({ sort })}
          view={view}
          onViewChange={(id) => savePrefs({ view: id })}
          onOpenFilters={() => setFiltersOpen(true)}
          filtersOpen={filtersOpen}
          onSchedule={scheduleNew}
          canSchedule={schedulable.length > 0}
          shown={visible.length}
          total={counted}
        />
      )}

      {showWorkspace && data.data.not_applied_count > 0 && (
        <p className="iv-note">
          <Info size={14} aria-hidden="true" />
          {data.data.not_applied_count === 1 ? "1 saved application is" : `${data.data.not_applied_count} saved applications are`} not submitted yet, so {data.data.not_applied_count === 1 ? "it can't" : "they can't"} have interviews.
        </p>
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

      {data.error && data.data && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Could not refresh interviews: {data.error}
          <Button variant="ghost" size="sm" onClick={() => data.reload()}>
            Try again
          </Button>
        </p>
      )}

      <div className={`iv-content is-${view}`}>{content}</div>

      <InterviewFilters open={filtersOpen} onClose={() => setFiltersOpen(false)} filters={filters} onChange={setFilters} shown={visible.length} />

      {openItem && !dialog && (
        <InterviewDrawer
          item={openItem}
          allItems={items}
          emailEnabled={Boolean(data.data?.email_reminders?.enabled)}
          now={now}
          busy={isBusy(openItem)}
          onClose={() => setOpenKey(null)}
          onEdit={edit}
          onAddDetails={addDetails}
          onAddRound={addRound}
          onPrepare={openPrep}
          onUpdate={data.updateRound}
          onCancelRound={data.cancelRound}
          onDeleteRound={data.deleteRound}
          onSyncDate={data.syncDate}
          onOpenItem={(other) => setOpenKey(other.key)}
        />
      )}

      {dialog && (
        <ScheduleDialog
          mode={dialog.mode}
          initial={dialog.initial}
          round={dialog.round}
          application={dialog.application}
          schedulable={schedulable}
          now={now}
          onSubmit={submitDialog}
          onClose={() => setDialog(null)}
        />
      )}
    </div>
  );
}

export default InterviewsPage;
