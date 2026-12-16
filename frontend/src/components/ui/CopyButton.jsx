import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";

import { copyText } from "../../formAssistance";
import Button from "./Button";

// Copies text to the clipboard (free, nothing is sent anywhere) and says
// whether it worked.
function CopyButton({ text, label = "Copy", what = "", size = "sm", variant = "ghost", className = "" }) {
  const [feedback, setFeedback] = useState(null);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const empty = !String(text ?? "").trim();

  return (
    <span className={`copy-button ${className}`}>
      <Button
        size={size}
        variant={variant}
        icon={feedback?.ok ? Check : Copy}
        disabled={empty}
        aria-label={what ? `${label} ${what}` : undefined}
        onClick={async () => {
          const result = await copyText(text);
          setFeedback(result);
          clearTimeout(timer.current);
          timer.current = setTimeout(() => setFeedback(null), 2000);
        }}
      >
        {feedback?.ok ? "Copied" : label}
      </Button>
      <span className="sr-only" role="status" aria-live="polite">
        {feedback ? feedback.message : ""}
      </span>
      {feedback && !feedback.ok && <span className="copy-button-error">{feedback.message}</span>}
    </span>
  );
}

export default CopyButton;
