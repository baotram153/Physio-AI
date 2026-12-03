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
  : paths[P]["post"] extends {
      responses: { 201: { content: { "application/json": infer T } } };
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

  /** The API's structured `detail` object when present (e.g. the
   * required-info gate's `{code, missing}` payload). */
  readonly detailPayload: Record<string, unknown> | null;

  constructor(
    readonly status: number,
    message: string,
    detail: string | null = null,
    detailPayload: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.detail = detail;
    this.detailPayload = detailPayload;
  }
}

async function parseError(method: string, path: string, response: Response) {
  let detail: string | null = null;
  let detailPayload: Record<string, unknown> | null = null;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    } else if (
      body.detail !== null &&
      typeof body.detail === "object" &&
      !Array.isArray(body.detail)
    ) {
      detailPayload = body.detail as Record<string, unknown>;
    }
  } catch {
    // Non-JSON error body — the status line is enough.
  }
  const suffix = detail ? `: ${detail}` : "";
  return new ApiError(
    response.status,
    `${method} ${path} failed (${response.status})${suffix}`,
    detail,
    detailPayload,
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

/**
 * Multipart POST (the audio upload, plan §6.3). The browser sets the
 * multipart boundary — never assign Content-Type manually.
 */
export async function apiPostForm<T>(
  path: string,
  form: FormData,
): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
    body: form,
  });
  if (!response.ok) {
    throw await parseError("POST", path, response);
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T;
}
