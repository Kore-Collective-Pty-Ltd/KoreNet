"use strict";

/**
 * Framework-neutral KoreNet Release 777 Adaptive Card invoke adapter.
 *
 * This module is a compatibility implementation for JavaScript/TypeScript bot
 * hosts. The host remains responsible for authenticating the Bot Framework
 * activity and supplying Bot Framework token callbacks. This adapter enforces
 * the same boundary as the canonical C# Teams handler: tenant binding,
 * injected actor identity, no delegated-token forwarding, exact endpoint
 * validation, LICK signing, audit emission, and no direct execution authority.
 */

const crypto = require("crypto");

const SUPPORTED_VERBS = new Set([
  "korenet.777.full.auto",
  "korenet.777.status",
  "korenet.777.bootstrap",
  "korenet.777.auto_go_live",
]);
const GUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function invokeError(status, message) {
  return {
    status: 200,
    body: {
      statusCode: status,
      type: "application/vnd.microsoft.error",
      value: { code: "Release777Bridge", message },
    },
  };
}

function loginRequired(connectionName, signInLink) {
  return {
    status: 200,
    body: {
      statusCode: 401,
      type: "application/vnd.microsoft.activity.loginRequest",
      value: {
        text: "Sign in to evaluate the KoreNet 777 orchestration gates",
        connectionName,
        buttons: [{ type: "signin", title: "Sign in", value: signInLink }],
      },
    },
  };
}

function text(value) {
  return typeof value === "string" && value.trim() ? value : null;
}

function isGuid(value) {
  return typeof value === "string" && GUID_PATTERN.test(value);
}

function canonicalizeJsonText(bodyText) {
  if (!bodyText || !bodyText.trim()) return "";
  try {
    return JSON.stringify(JSON.parse(bodyText));
  } catch {
    return bodyText.trim();
  }
}

function decodeLickKey(secret) {
  if (!secret || typeof secret !== "string") {
    throw new Error("LICK HMAC key is required");
  }
  try {
    const decoded = Buffer.from(secret, "base64");
    if (decoded.length > 0) return decoded;
  } catch {
    // The canonical signer falls back to UTF-8 bytes when the secret is not base64.
  }
  return Buffer.from(secret, "utf8");
}

function signLick(bodyText, timestampSeconds, keyBytes) {
  const canonical = canonicalizeJsonText(bodyText);
  return crypto
    .createHmac("sha256", keyBytes)
    .update(`${canonical}\n${timestampSeconds}`, "utf8")
    .digest("hex");
}

function validateEndpoint(endpoint) {
  let url;
  try {
    url = new URL(endpoint || "");
  } catch {
    return null;
  }
  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== "/api/korenet/orchestrator/release777/invoke"
  ) {
    return null;
  }
  return url;
}

function cloneJson(value) {
  return value && typeof value === "object" ? JSON.parse(JSON.stringify(value)) : {};
}

function extractAction(invokeValue) {
  const value = cloneJson(invokeValue);
  const action = value.action && typeof value.action === "object" ? value.action : {};
  const data = action.data && typeof action.data === "object" ? action.data : {};
  return { value, action, data };
}

async function emitAudit(audit, eventType, correlationId, properties) {
  await audit(eventType, correlationId, {
    ...properties,
    correlationId,
    timestampUtc: new Date().toISOString(),
  });
}

async function postSignedJson({ url, bodyText, correlationId, keyBytes, fetchImpl }) {
  const timestampSeconds = Math.floor(Date.now() / 1000);
  const response = await fetchImpl(url, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "X-Correlation-ID": correlationId,
      "x-lick-ts": String(timestampSeconds),
      "x-lick-sig": signLick(bodyText, timestampSeconds, keyBytes),
      "x-lick-variant": "js-release777",
    },
    body: bodyText,
  });
  const responseText = await response.text();
  let responseBody;
  try {
    responseBody = responseText ? JSON.parse(responseText) : {};
  } catch {
    throw new Error("Release777 orchestration service returned non-JSON content");
  }
  return { ok: response.ok, status: response.status, body: responseBody };
}

/**
 * Handle a Teams adaptiveCard/action invoke.
 *
 * Required options:
 * - activity: authenticated Bot Framework invoke activity
 * - endpoint: exact HTTPS Release777 invoke endpoint
 * - tenantId: expected Teams tenant GUID
 * - oauthConnectionName: configured Bot Framework OAuth connection
 * - lickKey: service HMAC key, base64 or UTF-8, supplied by secret infrastructure
 * - getUserToken(activity, connectionName): host callback returning token or empty
 * - getSignInResource(activity, connectionName): host callback returning sign-in URL
 * - audit(eventType, correlationId, properties): durable audit/event callback
 *
 * Optional:
 * - fetchImpl: fetch-compatible transport for tests or enterprise networking
 *
 * Returns null when the invoke is not a Release777 action. Errors are returned
 * in Bot Framework invoke-response form and never thrown across the bot boundary.
 */
async function handleRelease777AdaptiveCardAction(options) {
  const {
    activity,
    endpoint,
    tenantId,
    oauthConnectionName,
    lickKey,
    getUserToken,
    getSignInResource,
    audit,
    fetchImpl = globalThis.fetch,
  } = options || {};

  if (!activity || activity.name !== "adaptiveCard/action") return null;
  if (typeof audit !== "function" || typeof getUserToken !== "function" || typeof getSignInResource !== "function") {
    return invokeError(503, "Release777 bridge dependencies are incomplete");
  }

  const { value, action, data } = extractAction(activity.value);
  const actionType = text(action.type);
  const verb = text(action.verb) || text(data.action);
  if ((actionType !== "Action.Execute" && actionType !== "Action.Submit") || !verb || !SUPPORTED_VERBS.has(verb)) {
    return null;
  }
  if (actionType === "Action.Submit" && text(data.action) !== verb) return null;

  const activityTenant = activity.channelData && activity.channelData.tenant && activity.channelData.tenant.id;
  const actorAadId = activity.from && activity.from.aadObjectId;
  if (!isGuid(tenantId) || !isGuid(activityTenant) || tenantId.toLowerCase() !== activityTenant.toLowerCase() || !isGuid(actorAadId)) {
    return invokeError(403, "Authenticated tenant-bound Teams activity required");
  }

  const url = validateEndpoint(endpoint);
  if (!oauthConnectionName || !url || typeof fetchImpl !== "function") {
    return invokeError(503, "Release777 orchestrator configuration is incomplete");
  }

  const correlationId = isGuid(data.correlationId) ? data.correlationId : crypto.randomUUID();
  try {
    const tokenResult = await getUserToken(activity, oauthConnectionName);
    const delegatedToken = tokenResult && (tokenResult.token || tokenResult.Token);
    if (!delegatedToken) {
      const signInResource = await getSignInResource(activity, oauthConnectionName);
      const signInLink = signInResource && (signInResource.signInLink || signInResource.SignInLink);
      return loginRequired(oauthConnectionName, signInLink || "");
    }

    data.actorAadId = actorAadId.toLowerCase();
    data.correlationId = correlationId;
    delete data.actorGroups;
    delete data.actorDisplayName;
    delete data.actorUpn;
    action.data = data;
    value.action = action;

    // The delegated token proves user sign-in to the bot host. It is deliberately
    // not forwarded downstream; the backend trusts only the LICK-signed service
    // call and the tenant-bound actor identity injected above.
    const payload = { type: "invoke", name: "adaptiveCard/action", value };
    const bodyText = JSON.stringify(payload);
    const keyBytes = decodeLickKey(lickKey);
    const result = await postSignedJson({ url, bodyText, correlationId, keyBytes, fetchImpl });

    await emitAudit(audit, "release777.orchestration", correlationId, {
      verb,
      httpStatus: String(result.status),
      tenantId: tenantId.toLowerCase(),
    });

    if (!result.ok) {
      return invokeError(result.status, "Release777 orchestration service rejected the request");
    }
    if (!Number.isInteger(result.body.statusCode) || typeof result.body.type !== "string") {
      return invokeError(502, "Invalid Release777 orchestration service response");
    }
    return { status: 200, body: result.body };
  } catch (error) {
    await emitAudit(audit, "release777.orchestration.failed", correlationId, {
      verb,
      errorType: error && error.constructor ? error.constructor.name : "Error",
    });
    return invokeError(502, "Release777 evaluation result is unknown; inspect the audit event before retrying");
  }
}

module.exports = {
  SUPPORTED_VERBS,
  canonicalizeJsonText,
  signLick,
  validateEndpoint,
  handleRelease777AdaptiveCardAction,
};
