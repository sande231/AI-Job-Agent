import { useState } from "react";
import { FileDown, Printer } from "lucide-react";

import { downloadLetterDocx, letterParts, printLetter } from "../../documentExport";
import { unresolvedPlaceholders } from "../../text";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

// Word (.docx) and print / Save as PDF for a saved cover letter, laid out
// as a business letter. Free and local: the file is made in the browser.
// A letter that still has [placeholders] is only exported after asking.
function LetterExportButtons({ content, contact, company, fileName, disabledReason = "" }) {
  const [status, setStatus] = useState("");
  const [pending, setPending] = useState(null); // "docx" | "print" | null
  const disabled = Boolean(disabledReason) || !String(content ?? "").trim();
  const holes = unresolvedPlaceholders(content);
  const parts = () => letterParts({ content, contact, company, date: new Date() });

  const run = (kind) => {
    if (kind === "docx") {
      downloadLetterDocx(fileName, parts());
      setStatus("Word file downloaded.");
    } else {
      printLetter(parts());
    }
  };
  const start = (kind) => (holes.length ? setPending(kind) : run(kind));

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        icon={FileDown}
        disabled={disabled}
        title={disabledReason || undefined}
        onClick={() => start("docx")}
      >
        Download .docx
      </Button>
      <Button
        variant="secondary"
        size="sm"
        icon={Printer}
        disabled={disabled}
        title={disabledReason || undefined}
        onClick={() => start("print")}
      >
        Print / Save as PDF
      </Button>
      <span className="sr-only" role="status">
        {status}
      </span>
      <ConfirmDialog
        open={pending !== null}
        title="This letter still has placeholders"
        message={`Replace these before you send it: ${holes.join(", ")}. Export anyway?`}
        confirmLabel={pending === "print" ? "Print anyway" : "Download anyway"}
        cancelLabel="Go back and edit"
        onConfirm={() => {
          const kind = pending;
          setPending(null);
          run(kind);
        }}
        onCancel={() => setPending(null)}
      />
    </>
  );
}

export default LetterExportButtons;
