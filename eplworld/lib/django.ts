import "server-only";

export async function django(path: string, init?: RequestInit) {
  const base = process.env.DJANGO_API_URL || "http://127.0.0.1:8018";
  const headers = new Headers(init?.headers);
  if (process.env.DJANGO_API_KEY) headers.set("x-api-key", process.env.DJANGO_API_KEY);
  return fetch(new URL(path, base), {
    ...init, headers, cache: "no-store", signal: init?.signal ?? AbortSignal.timeout(6000),
  });
}
