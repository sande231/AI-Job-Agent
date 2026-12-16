// One place for every call to the FastAPI backend.
//
// - The backend URL is defined once. To use a different one, create
//   frontend/.env.local with: VITE_API_BASE_URL=http://127.0.0.1:8000
// - Every failed request throws an ApiError whose message is safe to
//   show to the user.

export const API_BASE_URL = (
  import.meta.env?.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const NETWORK_ERROR_MESSAGE =
  "Cannot reach the AI Job Agent server. Make sure the backend is running, then try again.";

export const UNEXPECTED_ERROR_MESSAGE =
  "Something unexpected went wrong. Please try again.";

// Used only when the server does not send its own error message.
const FALLBACK_MESSAGES = {
  400: "The request could not be completed. Please check your input and try again.",
  404: "That item could not be found. It may have been deleted.",
  409: "This action conflicts with the current data. Refresh the page and try again.",
  422: "Some information is missing or invalid.",
  500: "Something went wrong on the server. Please try again.",
  502: "An outside service (AI, job search or Gmail) returned an error. Please try again later.",
  503: "A required service is not available right now. Please try again later.",
};

export class ApiError extends Error {
  constructor(
    message,
    { status = 0, code = "unknown_error", details = [] } = {}
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

// ---------------------------------------------------------
// Backend connection status (the sidebar indicator).
// Every request updates it: any HTTP response means the backend was
// reached; a network failure means it was not.
// ---------------------------------------------------------

export const CONNECTION = {
  CHECKING: "checking",
  CONNECTED: "connected",
  DISCONNECTED: "disconnected",
};

let connectionState = CONNECTION.CHECKING;
const connectionListeners = new Set();

export function getConnectionState() {
  return connectionState;
}

/** Subscribe to changes; returns the unsubscribe function. */
export function onConnectionChange(listener) {
  connectionListeners.add(listener);
  return () => connectionListeners.delete(listener);
}

function setConnectionState(next) {
  if (next === connectionState) {
    return;
  }

  connectionState = next;
  connectionListeners.forEach((listener) => listener(next));
}

/** Ask the backend if it is up (GET /, which needs no data). */
export async function checkConnection() {
  try {
    await apiRequest("/");
  } catch {
    // apiRequest already recorded the result.
  }

  return connectionState;
}

function fallbackMessage(status) {
  if (FALLBACK_MESSAGES[status]) {
    return FALLBACK_MESSAGES[status];
  }

  if (status >= 500) {
    return FALLBACK_MESSAGES[500];
  }

  return "The request failed. Please try again.";
}

/**
 * Call the backend and return the parsed JSON response.
 *
 * apiRequest("/applications")
 * apiRequest("/applications/1/status", { method: "PUT", body: { status: "Offer" } })
 * apiRequest("/upload-resume", { method: "POST", formData })
 */
export async function apiRequest(
  path,
  { method = "GET", body, formData } = {}
) {
  const options = { method };

  if (formData) {
    options.body = formData;
  } else if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }

  let response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    setConnectionState(CONNECTION.DISCONNECTED);
    throw new ApiError(NETWORK_ERROR_MESSAGE, {
      code: "network_error",
    });
  }

  setConnectionState(CONNECTION.CONNECTED);

  let data = null;

  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const error = data?.error;

    const message =
      typeof error?.message === "string" && error.message
        ? error.message
        : fallbackMessage(response.status);

    throw new ApiError(message, {
      status: response.status,
      code: error?.code || "http_error",
      details: Array.isArray(error?.details) ? error.details : [],
    });
  }

  if (data === null) {
    throw new ApiError(
      "The server sent a response that could not be read. Please try again.",
      { status: response.status, code: "invalid_response" }
    );
  }

  return data;
}

/** A message that is always safe to show the user. */
export function getErrorMessage(error) {
  if (error instanceof ApiError) {
    return error.message;
  }

  return UNEXPECTED_ERROR_MESSAGE;
}

/** True when the error is an HTTP error with this status code. */
export function isHttpStatus(error, status) {
  return error instanceof ApiError && error.status === status;
}
