import { useEffect, useReducer } from "react";

interface Entry {
  data?: unknown;
  error?: string;
  loading: boolean;
}

const entries = new Map<string, Entry>();
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach(function (fn) { fn(); });
}

export function invalidate(_prefixes: string[]) {
  // 写操作成功后清空读缓存，列表 / 详情 / 弹窗 / 日报都从权威接口重新拉取
  if (entries.size === 0) return;
  entries.clear();
  notify();
}

export function refresh(key: string) {
  if (entries.delete(key)) notify();
}

export function useResource<T>(key: string, loader: () => Promise<T>): { data?: T; error?: string; loading: boolean } {
  const [, force] = useReducer(function (x: number) { return x + 1; }, 0);
  useEffect(function () {
    const fn = function () { force(); };
    listeners.add(fn);
    return function () { listeners.delete(fn); };
  }, []);
  useEffect(function () {
    const existing = entries.get(key);
    if (!existing) {
      entries.set(key, { loading: true });
      notify();
      loader()
        .then(function (data) { entries.set(key, { data: data, loading: false }); notify(); })
        .catch(function (err) { entries.set(key, { error: err && err.message ? String(err.message) : "加载失败", loading: false }); notify(); });
    }
  });
  const entry = entries.get(key);
  return entry ? (entry as { data?: T; error?: string; loading: boolean }) : { loading: true };
}
