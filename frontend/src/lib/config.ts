/** Base URL of the Genesis backend API, including the /api/v1 prefix. */
export const API_BASE_URL: string =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://127.0.0.1:8000/api/v1";
