import type { paths } from "./schema";

export type ApiPaths = keyof paths & string;

export type GetResponse<P extends ApiPaths> = paths[P]["get"] extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiGet<P extends ApiPaths>(
  path: P,
  params?: URLSearchParams,
): Promise<GetResponse<P>> {
  const serialized = params?.toString();
  const query = serialized ? `?${serialized}` : "";
  const response = await fetch(`${path}${query}`, {
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new ApiError(
      response.status,
      `GET ${path} failed (${response.status})`,
    );
  }
  if (response.status === 204) {
    return undefined as GetResponse<P>;
  }
  return (await response.json()) as GetResponse<P>;
}
