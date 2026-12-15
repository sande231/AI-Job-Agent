// Tests for src/api.js. Run with: npm test
// Uses Node's built-in test runner - no extra packages needed.
// fetch is replaced with a fake, so no real server is contacted.

import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import {
  API_BASE_URL,
  ApiError,
  NETWORK_ERROR_MESSAGE,
  UNEXPECTED_ERROR_MESSAGE,
  apiRequest,
  getErrorMessage,
  isHttpStatus,
} from "./api.js";

const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

function fakeFetch(handler) {
  const calls = [];

  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    return handler(url, options);
  };

  return calls;
}

function jsonResponse(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function serverError(status, code, message, details) {
  return jsonResponse(status, {
    error: { status, code, message, ...(details ? { details } : {}) },
  });
}

async function catchError(promise) {
  try {
    await promise;
  } catch (error) {
    return error;
  }

  assert.fail("Expected the request to fail");
}

// ---------------------------------------------------------
// Successful requests
// ---------------------------------------------------------

test("default backend URL is the local FastAPI server", () => {
  assert.equal(API_BASE_URL, "http://127.0.0.1:8000");
});

test("GET returns the parsed JSON", async () => {
  const calls = fakeFetch(() =>
    jsonResponse(200, { total_applications: 2 })
  );

  const data = await apiRequest("/applications");

  assert.deepEqual(data, { total_applications: 2 });
  assert.equal(calls[0].url, "http://127.0.0.1:8000/applications");
  assert.equal(calls[0].options.method, "GET");
});

test("JSON body is sent with the right header", async () => {
  const calls = fakeFetch(() => jsonResponse(200, { ok: true }));

  await apiRequest("/applications/1/status", {
    method: "PUT",
    body: { status: "Offer" },
  });

  assert.equal(calls[0].options.method, "PUT");
  assert.equal(
    calls[0].options.headers["Content-Type"],
    "application/json"
  );
  assert.equal(calls[0].options.body, '{"status":"Offer"}');
});

test("form data is sent as-is (browser sets the header)", async () => {
  const calls = fakeFetch(() => jsonResponse(200, { ok: true }));
  const formData = new FormData();

  formData.append("file", "pdf-bytes");

  await apiRequest("/upload-resume", { method: "POST", formData });

  assert.equal(calls[0].options.body, formData);
  assert.equal(calls[0].options.headers, undefined);
});

// ---------------------------------------------------------
// Errors from the backend
// ---------------------------------------------------------

test("server error message, status, code and details are kept", async () => {
  fakeFetch(() =>
    serverError(
      422,
      "validation_error",
      "Some information is missing or invalid (status: bad).",
      [{ field: "status", message: "bad" }]
    )
  );

  const error = await catchError(apiRequest("/applications"));

  assert.ok(error instanceof ApiError);
  assert.equal(error.status, 422);
  assert.equal(error.code, "validation_error");
  assert.equal(
    error.message,
    "Some information is missing or invalid (status: bad)."
  );
  assert.deepEqual(error.details, [{ field: "status", message: "bad" }]);
});

test("404 / 409 / 503 from the server show the server's message", async () => {
  for (const [status, code, message] of [
    [404, "application_not_found", "Application 9 was not found."],
    [409, "job_already_moved", "This job has already been moved."],
    [503, "ai_service_busy", "The AI service is busy."],
  ]) {
    fakeFetch(() => serverError(status, code, message));

    const error = await catchError(apiRequest("/x"));

    assert.equal(error.status, status);
    assert.equal(error.code, code);
    assert.equal(error.message, message);
  }
});

test("errors without a JSON body get a friendly fallback", async () => {
  const cases = [
    [400, /check your input/],
    [404, /could not be found/],
    [409, /conflicts/],
    [422, /missing or invalid/],
    [500, /Something went wrong on the server/],
    [502, /outside service/],
    [503, /not available/],
    [504, /Something went wrong on the server/],
    [418, /The request failed/],
  ];

  for (const [status, expected] of cases) {
    fakeFetch(
      () => new Response("<html>Gateway error</html>", { status })
    );

    const error = await catchError(apiRequest("/x"));

    assert.equal(error.status, status);
    assert.match(error.message, expected);
    assert.doesNotMatch(error.message, /html/i);
  }
});

test("old-style or empty error bodies fall back too", async () => {
  fakeFetch(() => jsonResponse(500, { detail: "Traceback ..." }));
  let error = await catchError(apiRequest("/x"));
  assert.match(error.message, /Something went wrong on the server/);

  fakeFetch(() => jsonResponse(404, { error: { message: "" } }));
  error = await catchError(apiRequest("/x"));
  assert.match(error.message, /could not be found/);
});

test("server unreachable gives a clear network message", async () => {
  fakeFetch(() => {
    throw new TypeError("Failed to fetch");
  });

  const error = await catchError(apiRequest("/dashboard"));

  assert.ok(error instanceof ApiError);
  assert.equal(error.code, "network_error");
  assert.equal(error.status, 0);
  assert.equal(error.message, NETWORK_ERROR_MESSAGE);
});

test("a 200 response that is not JSON is an error", async () => {
  fakeFetch(() => new Response("not json", { status: 200 }));

  const error = await catchError(apiRequest("/dashboard"));

  assert.equal(error.code, "invalid_response");
});

// ---------------------------------------------------------
// Helpers
// ---------------------------------------------------------

test("getErrorMessage hides programming errors from the user", () => {
  assert.equal(
    getErrorMessage(new TypeError("Cannot read properties of undefined")),
    UNEXPECTED_ERROR_MESSAGE
  );
  assert.equal(getErrorMessage("oops"), UNEXPECTED_ERROR_MESSAGE);
  assert.equal(
    getErrorMessage(new ApiError("Friendly", { status: 404 })),
    "Friendly"
  );
});

test("isHttpStatus checks ApiError status only", () => {
  const notFound = new ApiError("x", { status: 404 });

  assert.equal(isHttpStatus(notFound, 404), true);
  assert.equal(isHttpStatus(notFound, 409), false);
  assert.equal(isHttpStatus(new Error("x"), 404), false);
});
