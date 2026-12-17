import Button from "../ui/Button";

// One clear message when the profile was saved from another tab or window
// while this one had edits. Nothing was saved here and the edits are
// still in the form; the user chooses explicitly: keep editing on top of
// the latest saved version, or discard the edits. Used by every profile
// section, so a conflict never shows two banners.
function ConflictNotice({ onReload, onKeep, what = "edits", message = "", reloadLabel = "Discard my edits and load the latest" }) {
  return (
    <div className="profile-conflict" role="alert">
      <p>
        {message || `Your profile was changed in another tab or window, so nothing was saved here. Your ${what} are still here.`}
      </p>
      <div className="profile-conflict-actions">
        {onKeep && (
          <Button variant="primary" onClick={onKeep}>
            Keep my edits and review
          </Button>
        )}
        <Button onClick={onReload}>{reloadLabel}</Button>
      </div>
    </div>
  );
}

export default ConflictNotice;
