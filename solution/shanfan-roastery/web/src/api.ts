export class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function toError(response: Response): Promise<ApiError> {
  let code = "HTTP_" + response.status;
  let message = response.statusText || "请求失败";
  try {
    const data = await response.json();
    const detail = data && data.detail;
    if (detail && typeof detail === "object" && !Array.isArray(detail)) {
      if (detail.code) code = String(detail.code);
      if (detail.message) message = String(detail.message);
    } else if (typeof detail === "string") {
      message = detail;
    }
  } catch (ignored) {
    /* 保留默认错误信息 */
  }
  return new ApiError(response.status, code, message);
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch("/api/v1" + path, { headers: { "Accept": "application/json" } });
  if (!response.ok) throw await toError(response);
  return response.json() as Promise<T>;
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch("/api/v1" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw await toError(response);
  return response.json() as Promise<T>;
}
