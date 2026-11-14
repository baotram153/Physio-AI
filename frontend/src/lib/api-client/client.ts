import type { paths } from "./schema";

export type ApiPaths = keyof paths & string;

export type GetResponse<P extends ApiPaths> = paths[P]["get"] extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;

export type PostResponse<P extends ApiPaths> = paths[P]["post"] extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;

export type PostBody<P extends ApiPaths> = paths[P]["post"] extends {
  requestBody: { content: { "application/json": infer B } };
}
  ? B
  : undefined;

export type PutResponse<P extends ApiPaths> = paths[P]["put"] extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;

export type PutBody<P extends ApiPaths> = paths[P]["put"] extends {
  requestBody: { content: { "application/json": infer B } };
}
  ? B
  : undefined;

export class ApiError extends Error {
  /** The API's machine-readable `detail` string when present. */
  readonly detail: string | null;

  constructor(
    readonly status: number,
    message: string,
    detail: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.detail = detail;
  }
}

async function parseError(method: string, path: string, response: Response) {
  let detail: string | null = null;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    }
  } catch {
    // Non-JSON error body — the status line is enough.
  }
  const suffix = detail ? `: ${detail}` : "";
  return new ApiError(
    response.status,
    `${method} ${path} failed (${response.status})${suffix}`,
    detail,
  );
}

/**
 * `path` accepts either a literal API path (autocomplete-friendly) or a
 * dynamically built one (e.g. `/api/v1/invitations/by-token/${token}`); pass
 * the path generic explicitly when building paths dynamically so the
 * response type stays correct.
 */
type ApiPathArg = string & {};

export async function apiGet<P extends ApiPaths>(
  path: P | ApiPathArg,
  params?: URLSearchParams,
): Promise<GetResponse<P>> {
  const serialized = params?.toString();
  const query = serialized ? `?${serialized}` : "";
  const response = await fetch(`${path}${query}`, {
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw await parseError("GET", path, response);
  }
  if (response.status === 204) {
    return undefined as GetResponse<P>;
  }
  return (await response.json()) as GetResponse<P>;
}

export async function apiPost<P extends ApiPaths>(
  path: P | ApiPathArg,
  body: PostBody<P>,
): Promise<PostResponse<P>> {
  const response = await fetch(path, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw await parseError("POST", path, response);
  }
  if (response.status === 204) {
    return undefined as PostResponse<P>;
  }
  return (await response.json()) as PostResponse<P>;
}

export async function apiPut<P extends ApiPaths>(
  path: P | ApiPathArg,
  body: PutBody<P>,
): Promise<PutResponse<P>> {
  const response = await fetch(path, {
    method: "PUT",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw await parseError("PUT", path, response);
  }
  if (response.status === 204) {
    return undefined as PutResponse<P>;
  }
  return (await response.json()) as PutResponse<P>;
}
