import type { components, paths } from "./openapi";
import { getApiUrl } from "../app/urls.mjs";

export type User = components["schemas"]["User"];
export type AuthResponse = components["schemas"]["AuthResponse"];
export type Guild = components["schemas"]["Guild"];
export type Channel = components["schemas"]["Channel"];
export type Attachment = components["schemas"]["Attachment"];
export type Message = components["schemas"]["Message"];
export type Invite = components["schemas"]["Invite"];
export type PresignUploadResponse = components["schemas"]["PresignUploadResponse"];
export type VoiceTokenResponse = components["schemas"]["VoiceTokenResponse"];

type HttpMethod = "get" | "post" | "put" | "patch" | "delete";

export type ApiPath = keyof paths;

export type ApiMethod<P extends ApiPath> = {
  [M in HttpMethod]: paths[P][M] extends Record<string, unknown> ? M : never;
}[HttpMethod];

type Operation<P extends ApiPath, M extends ApiMethod<P>> = Exclude<paths[P][M], undefined>;

type OperationParameters<Op> = Op extends { parameters: infer Params } ? Params : never;
type PathParamsOf<Op> = OperationParameters<Op> extends { path?: infer P } ? Exclude<P, undefined> : never;
type QueryParamsOf<Op> = OperationParameters<Op> extends { query?: infer Q } ? Exclude<Q, undefined> : never;

type RequestBodyOf<Op> = Op extends { requestBody: { content: { "application/json": infer B } } }
  ? B
  : Op extends { requestBody?: { content: { "application/json": infer B } } }
    ? B | undefined
    : never;

type ResponsesOf<Op> = Op extends { responses: infer R } ? R : never;

type JsonContent<R> = R extends { content: { "application/json": infer T } } ? T : void;

type SuccessResponseOf<Op> =
  200 extends keyof ResponsesOf<Op>
    ? JsonContent<ResponsesOf<Op>[200]>
    : 201 extends keyof ResponsesOf<Op>
      ? JsonContent<ResponsesOf<Op>[201]>
      : 204 extends keyof ResponsesOf<Op>
        ? void
        : void;

export type ApiRequestOptions<P extends ApiPath, M extends ApiMethod<P>> = {
  token?: string | null;
  onRefreshSession?: () => Promise<string | null>;
  onUnauthorized?: () => void;
  retry?: boolean;
} & ([PathParamsOf<Operation<P, M>>] extends [never]
  ? { pathParams?: never }
  : { pathParams: PathParamsOf<Operation<P, M>> }) &
  ([QueryParamsOf<Operation<P, M>>] extends [never]
    ? { query?: never }
    : { query?: QueryParamsOf<Operation<P, M>> }) &
  ([RequestBodyOf<Operation<P, M>>] extends [never]
    ? { body?: never }
    : undefined extends RequestBodyOf<Operation<P, M>>
      ? { body?: Exclude<RequestBodyOf<Operation<P, M>>, undefined> }
      : { body: RequestBodyOf<Operation<P, M>> });

function buildUrl(
  path: string,
  pathParams?: Record<string, string>,
  query?: Record<string, string | number | boolean | undefined>,
): string {
  let resolved = path;
  if (pathParams) {
    for (const [key, value] of Object.entries(pathParams)) {
      resolved = resolved.replace(`{${key}}`, encodeURIComponent(value));
    }
  }
  const search = new URLSearchParams();
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return `${getApiUrl()}/api/v1${resolved}${qs ? `?${qs}` : ""}`;
}

export async function apiRequest<P extends ApiPath, M extends ApiMethod<P>>(
  path: P,
  method: M,
  options: ApiRequestOptions<P, M>,
): Promise<SuccessResponseOf<Operation<P, M>>> {
  const {
    token = null,
    onRefreshSession,
    onUnauthorized,
    retry = true,
    pathParams,
    query,
    body,
  } = options as {
    token?: string | null;
    onRefreshSession?: () => Promise<string | null>;
    onUnauthorized?: () => void;
    retry?: boolean;
    pathParams?: Record<string, string>;
    query?: Record<string, string | number | boolean | undefined>;
    body?: unknown;
  };

  const url = buildUrl(String(path), pathParams, query);
  const res = await fetch(url, {
    method: method.toUpperCase(),
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });

  if (res.status === 401 && token && retry && !String(path).startsWith("/auth/")) {
    const newToken = await onRefreshSession?.();
    if (newToken) {
      return apiRequest(path, method, {
        ...options,
        token: newToken,
        retry: false,
      });
    }
    onUnauthorized?.();
    throw new Error("Session expired");
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    const msg = Array.isArray(err.detail)
      ? err.detail.map((d: { msg?: string }) => d.msg ?? "Validation error").join(", ")
      : typeof err.detail === "string"
        ? err.detail
        : "Request failed";
    throw new Error(msg);
  }

  if (res.status === 204) {
    return undefined as SuccessResponseOf<Operation<P, M>>;
  }
  return (await res.json()) as SuccessResponseOf<Operation<P, M>>;
}
