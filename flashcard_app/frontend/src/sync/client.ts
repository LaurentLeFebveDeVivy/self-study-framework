import type { components } from "../api/schema.gen";

export type SyncRequest = components["schemas"]["SyncRequest"];
export type SyncResponse = components["schemas"]["SyncResponse"];
export type PulledRecord = components["schemas"]["PulledRecord"];
export type DeviceResponse = components["schemas"]["DeviceResponse"];

export const PROTOCOL_VERSION = 1;
const API_BASE = import.meta.env.VITE_API_BASE ?? "";
const TIMEOUT_MS = 10_000;

/** The server answered, but refused or failed. */
export class SyncHttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}/api/v1${path}`, {
    ...init,
    signal: AbortSignal.timeout(TIMEOUT_MS),
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    throw new SyncHttpError(response.status, `Server responded with ${response.status}`);
  }
  return (await response.json()) as T;
}

export function postSync(token: string, body: SyncRequest): Promise<SyncResponse> {
  return request("/sync", token, { method: "POST", body: JSON.stringify(body) });
}

export function getDevice(token: string): Promise<DeviceResponse> {
  return request("/device", token);
}
