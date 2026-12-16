import { useState } from "react";
import { FileDown, Printer } from "lucide-react";

import { downloadLetterDocx, letterParts, printLetter } from "../../documentExport";
import Button from "../ui/Button";

// Word (.docx) and print / Save as PDF for a saved cover letter, laid out
// as a business letter. Free and local: the file is made in the browser.
function LetterExportButtons({ content, contact, company, fileName, disabledReason = "" }) {
  const [status, setStatus] = useState("");
  const disabled = Boolean(disabledReason) || !String(content ?? "").trim();
  const parts = () => letterParts({ content, contact, company, date: new Date() });

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        icon={FileDown}
        disabled={disabled}
        title={disabledReason || undefined}
        onClick={() => {
          downloadLetterDocx(fileName, parts());
          setStatus("Word file downloaded.");
        }}
      >
        Download .docx
      </Button>
      <Button
        variant="secondary"
        size="sm"
        icon={Printer}
        disabled={disabled}
        title={disabledReason || undefined}
        onClick={() => printLetter(parts())}
      >
        Print / Save as PDF
      </Button>
      <span className="sr-only" role="status">
        {status}
      </span>
    </>
  );
}

export default LetterExportButtons;
