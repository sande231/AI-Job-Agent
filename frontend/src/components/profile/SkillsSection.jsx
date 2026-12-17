import { useEffect, useState } from "react";
import { Plus, Search, X } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { canonicalSkill, filterSuggestions, isProfileConflict, skillBadge, skillKey } from "../../profile";
import { SKILL_CATEGORIES, filterSkills, groupSkills, parseSkillInput, skillsetBody, splitTags } from "../../profileWorkspace";
import { registerUnsaved } from "../../unsavedChanges";
import Button from "../ui/Button";
import ConflictNotice from "./ConflictNotice";

function startItems(profile) {
  return (profile?.skill_categories || []).map((item) => ({ ...item, note: item.note || "" }));
}

function startLanguages(profile) {
  const details = profile?.language_details || {};
  return (profile?.languages || []).map((name) => ({ name, note: details[name]?.note || "" }));
}

const snapshot = (items, languages) => JSON.stringify(skillsetBody(items, languages));

// Skills grouped by category (with an optional note, never a level or
// percentage) and spoken languages. A skill added here counts as
// confirmed by you; the AI may mention it in drafts.
// A category with more skills than this starts collapsed (view mode).
const COLLAPSE_OVER = 15;

function SkillsSection({ profile, onSave, onReload, onDirty, api = apiRequest }) {
  const details = Object.fromEntries((profile?.skill_details || []).map((detail) => [skillKey(detail.name), detail]));
  const [editing, setEditing] = useState(false);
  const [items, setItems] = useState([]);
  const [languages, setLanguages] = useState([]);
  const [baseVersion, setBaseVersion] = useState(0);
  const [query, setQuery] = useState("");
  const [addCategory, setAddCategory] = useState("auto");
  const [filter, setFilter] = useState("");
  const [languageInput, setLanguageInput] = useState("");
  const [catalog, setCatalog] = useState([]);
  const [notice, setNotice] = useState("");
  const [status, setStatus] = useState({ busy: false, error: "", message: "", conflict: false });

  const dirty = editing && snapshot(items, languages) !== snapshot(startItems(profile), startLanguages(profile));

  useEffect(() => registerUnsaved("profile-skills", () => dirty), [dirty]);
  useEffect(() => onDirty?.("skills", dirty), [onDirty, dirty]);

  const start = async () => {
    setItems(startItems(profile));
    setLanguages(startLanguages(profile));
    setBaseVersion(profile?.version ?? 0);
    setQuery("");
    setNotice("");
    setStatus({ busy: false, error: "", message: "", conflict: false });
    setEditing(true);
    if (catalog.length === 0) {
      try {
        const data = await api("/skills/catalog");
        setCatalog(Array.isArray(data?.skills) ? data.skills : []);
      } catch (error) {
        setNotice(`Suggestions unavailable: ${getErrorMessage(error)}`);
      }
    }
  };

  const cancel = () => {
    if (dirty && !window.confirm("Discard your unsaved skill changes?")) return;
    setEditing(false);
  };

  const defaultCategory = (name) => catalog.find((item) => skillKey(item.name) === skillKey(name))?.category || "other";

  const addSkills = (text) => {
    const result = parseSkillInput(text, items.map((item) => item.name), (name) => canonicalSkill(name, catalog));
    const chosen = addCategory !== "auto";
    if (items.length + result.added.length > 150) {
      setNotice("You can list at most 150 skills.");
      return;
    }
    setItems((current) => [...current, ...result.added.map((name) => ({ name, category: chosen ? addCategory : defaultCategory(name), note: "", chosen }))]);
    const parts = [];
    if (result.added.length) parts.push(`Added ${result.added.join(", ")}.`);
    if (result.duplicates.length) parts.push(`Already listed: ${result.duplicates.join(", ")}.`);
    if (result.tooLong.length) parts.push("A skill name can be at most 50 characters.");
    setNotice(parts.join(" ") || "Type a skill first.");
    if (result.added.length) setQuery("");
  };

  const updateItem = (name, change) => setItems((current) => current.map((item) => (item.name === name ? { ...item, ...change } : item)));

  const addLanguages = () => {
    const have = new Set(languages.map((item) => item.name.toLowerCase()));
    const added = splitTags(languageInput).filter((name) => !have.has(name.toLowerCase()) && name.length <= 60);
    if (languages.length + added.length > 20) {
      setNotice("You can list at most 20 languages.");
      return;
    }
    setLanguages((current) => [...current, ...added.map((name) => ({ name, note: "" }))]);
    setLanguageInput("");
  };

  const save = async () => {
    setStatus({ busy: true, error: "", message: "", conflict: false });
    try {
      const result = await onSave("skillset", skillsetBody(items, languages), baseVersion);
      setEditing(false);
      setStatus({ busy: false, error: "", message: result?.changed_fields?.length ? "Saved." : "No changes to save.", conflict: false });
    } catch (error) {
      setStatus({ busy: false, error: getErrorMessage(error), message: "", conflict: isProfileConflict(error) });
    }
  };

  const keepEdits = async () => {
    const latest = await onReload?.({ quiet: true });
    if (!latest) return;
    setBaseVersion(latest.version ?? 0);
    setStatus({ busy: false, error: "", message: "The latest version is loaded. Your skill edits are kept - Save to replace the saved list.", conflict: false });
  };

  const viewItems = startItems(profile);
  const shown = filterSkills(editing ? items : viewItems, filter);
  const groups = groupSkills(shown);
  const suggestions = editing ? filterSuggestions(catalog, splitTags(query).at(-1) || "", items.map((item) => item.name), 6) : [];
  const savedLanguages = startLanguages(profile);

  return (
    <section className="profile-section-card" aria-labelledby="skills-title">
      <header className="profile-section-header">
        <div>
          <h2 id="skills-title" className="profile-section-title" tabIndex={-1}>
            Skills
            <span className="profile-count">{(editing ? items : viewItems).length}</span>
            {dirty && <span className="profile-unsaved">Unsaved changes</span>}
          </h2>
          <p>Only list skills you really have. The AI may mention these in drafts, so a skill here counts as confirmed by you.</p>
        </div>
        {!editing && <Button onClick={start}>Edit</Button>}
      </header>

      {status.message && <p className="profile-inline-success" role="status">{status.message}</p>}
      {status.error && !status.conflict && (
        <div className="discovery-error" role="alert">
          {status.error}
        </div>
      )}
      {status.conflict && (
        <ConflictNotice
          what="skill edits"
          onKeep={keepEdits}
          onReload={() => {
            setEditing(false);
            setStatus({ busy: false, error: "", message: "", conflict: false });
            onReload?.();
          }}
        />
      )}

      {editing && (
        <div className="profile-skill-add">
          <label htmlFor="profile-skill-input">Add skills</label>
          <div className="profile-skill-add-row">
            <input
              id="profile-skill-input"
              className="profile-input"
              value={query}
              placeholder="e.g. Docker, PostgreSQL, Public speaking"
              autoComplete="off"
              aria-describedby="profile-skill-help"
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  addSkills(query);
                }
              }}
            />
            <label htmlFor="profile-skill-category" className="sr-only">Category for new skills</label>
            <select id="profile-skill-category" className="profile-input profile-skill-category" value={addCategory} onChange={(event) => setAddCategory(event.target.value)}>
              <option value="auto">Category: automatic</option>
              {SKILL_CATEGORIES.map((category) => <option key={category.value} value={category.value}>{category.label}</option>)}
            </select>
            <Button icon={Plus} onClick={() => addSkills(query)} disabled={!query.trim()}>Add</Button>
          </div>
          <p className="profile-field-help" id="profile-skill-help">
            Add one or several, separated by commas. Duplicates and other spellings (e.g. "postgres") are merged.
          </p>
          {notice && <p className="profile-field-help" role="status">{notice}</p>}
          {suggestions.length > 0 && (
            <ul className="profile-suggestions" aria-label="Suggestions">
              {suggestions.map((name) => (
                <li key={name}>
                  <button type="button" onClick={() => addSkills(name)}>+ {name}</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {(editing ? items : viewItems).length > 8 && (
        <div className="profile-skill-filter">
          <Search size={16} aria-hidden="true" />
          <label htmlFor="profile-skill-filter" className="sr-only">Filter skills</label>
          <input id="profile-skill-filter" className="profile-input" type="search" placeholder="Filter skills" value={filter} onChange={(event) => setFilter(event.target.value)} />
        </div>
      )}

      {groups.length === 0 ? (
        <div className="profile-empty">
          <p>{filter ? "No skills match this filter." : "No skills yet."}</p>
          {!editing && !filter && <Button variant="primary" onClick={start}>Add skills</Button>}
        </div>
      ) : (
        <div className="profile-skill-groups">
          {!editing && (
            <p className="profile-skill-legend">
              On each skill: <strong>Resume</strong> = found in your resume; <strong>You</strong> = added by you; <strong>Check</strong> = not found in your resume, please confirm.
            </p>
          )}
          {groups.map((group) => {
            const list = editing ? null : (
                <ul className="profile-skill-list">
                  {group.skills.map((item) => {
                    const detail = details[skillKey(item.name)];
                    const badge = detail ? skillBadge(detail) : { label: "Added by you", short: "You", tone: "manual" };
                    return (
                      <li key={item.name} className={`profile-skill ${badge.tone}`} title={item.note ? `${badge.label}. ${item.note}` : badge.label}>
                        {item.name}
                        <span className="profile-skill-source" aria-hidden="true">{badge.short || badge.label}</span>
                        <span className="sr-only">({badge.label})</span>
                        {item.note && <span className="profile-skill-note">{item.note}</span>}
                      </li>
                    );
                  })}
                </ul>
            );
            if (!editing) {
              // Large categories start closed; a filter opens every match.
              const startOpen = Boolean(filter) || group.skills.length <= COLLAPSE_OVER;
              return (
                <details key={`${group.value}-${filter ? "filtered" : "all"}`} className="profile-skill-group profile-skill-details" open={startOpen}>
                  <summary className="profile-skill-group-title">
                    {group.label} <span className="profile-muted">({group.skills.length})</span>
                  </summary>
                  {list}
                </details>
              );
            }
            return (
            <div key={group.value} className="profile-skill-group">
              <h3 className="profile-skill-group-title">
                {group.label} <span className="profile-muted">({group.skills.length})</span>
              </h3>
              {editing ? (
                <ul className="profile-skill-edit-list">
                  {group.skills.map((item) => (
                    <li key={item.name} className="profile-skill-edit">
                      <span className="profile-skill-name">{item.name}</span>
                      <label className="sr-only" htmlFor={`skill-cat-${skillKey(item.name)}`}>Category for {item.name}</label>
                      <select id={`skill-cat-${skillKey(item.name)}`} className="profile-input" value={item.category} onChange={(event) => updateItem(item.name, { category: event.target.value, chosen: true })}>
                        {SKILL_CATEGORIES.map((category) => <option key={category.value} value={category.value}>{category.label}</option>)}
                      </select>
                      <label className="sr-only" htmlFor={`skill-note-${skillKey(item.name)}`}>Note for {item.name}</label>
                      <input id={`skill-note-${skillKey(item.name)}`} className="profile-input" maxLength={120} placeholder="Note (optional), e.g. used in 2 class projects" value={item.note} onChange={(event) => updateItem(item.name, { note: event.target.value })} />
                      <Button size="sm" variant="ghost" icon={X} iconOnly onClick={() => setItems((current) => current.filter((other) => other.name !== item.name))}>
                        {`Remove ${item.name}`}
                      </Button>
                    </li>
                  ))}
                </ul>
              ) : list}
            </div>
            );
          })}
        </div>
      )}

      <div className="profile-skill-group profile-languages">
        <h3 className="profile-skill-group-title">Spoken languages</h3>
        {editing ? (
          <>
            <ul className="profile-skill-edit-list">
              {languages.map((item) => (
                <li key={item.name} className="profile-skill-edit">
                  <span className="profile-skill-name">{item.name}</span>
                  <label className="sr-only" htmlFor={`lang-note-${item.name}`}>Note for {item.name}</label>
                  <input id={`lang-note-${item.name}`} className="profile-input" maxLength={120} placeholder="Note (optional), e.g. native, conversational" value={item.note} onChange={(event) => setLanguages((current) => current.map((other) => (other.name === item.name ? { ...other, note: event.target.value } : other)))} />
                  <Button size="sm" variant="ghost" icon={X} iconOnly onClick={() => setLanguages((current) => current.filter((other) => other.name !== item.name))}>
                    {`Remove ${item.name}`}
                  </Button>
                </li>
              ))}
            </ul>
            <div className="profile-skill-add-row">
              <label htmlFor="profile-language-input" className="sr-only">Add languages</label>
              <input id="profile-language-input" className="profile-input" placeholder="e.g. English, Spanish" value={languageInput} onChange={(event) => setLanguageInput(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addLanguages(); } }} />
              <Button icon={Plus} onClick={addLanguages} disabled={!languageInput.trim()}>Add language</Button>
            </div>
          </>
        ) : savedLanguages.length ? (
          <ul className="profile-skill-list">
            {savedLanguages.map((item) => (
              <li key={item.name} className="profile-skill manual">
                {item.name}
                {item.note && <span className="profile-skill-note">{item.note}</span>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="profile-muted">None added. Optional.</p>
        )}
      </div>

      {editing && (
        <div className="profile-edit-actions profile-sticky-actions">
          <Button onClick={cancel} disabled={status.busy}>Cancel</Button>
          <Button variant="primary" onClick={save} disabled={status.busy || !dirty}>
            {status.busy ? "Saving..." : "Save"}
          </Button>
        </div>
      )}
      {!editing && viewItems.some((item) => item.category === "other" && !item.chosen) && (
        <p className="profile-field-help">Skills the app does not recognise are under Other until you choose a category.</p>
      )}
    </section>
  );
}

export default SkillsSection;
