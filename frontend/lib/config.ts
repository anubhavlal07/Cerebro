/**
 * Backend configuration. The FastAPI service runs at 127.0.0.1:8000 in dev and
 * allows CORS from :3000. Override with NEXT_PUBLIC_API_BASE_URL when needed.
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export const apiUrl = (path: string): string => `${API_BASE_URL}${path}`;
