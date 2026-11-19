import { FormEvent, useCallback, useEffect, useState } from "react";

type Appointment = {
  id: number;
  name: string;
  phone: string;
  specialty: string | null;
  comment: string;
  status: "new" | "confirmed" | "done" | "cancelled";
  created_at: string;
};

const STATUS_LABEL: Record<Appointment["status"], string> = {
  new: "Новая",
  confirmed: "Подтверждена",
  done: "Завершена",
  cancelled: "Отменена",
};

const TOKEN_KEY = "balance_admin_token";
const ROLE_KEY = "balance_admin_role";

export default function Admin() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? "");
  const [role, setRole] = useState(() => sessionStorage.getItem(ROLE_KEY) ?? "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [items, setItems] = useState<Appointment[]>([]);

  const logout = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(ROLE_KEY);
    setToken("");
    setItems([]);
  }, []);

  const api = useCallback(
    async (path: string, init: RequestInit = {}) => {
      const res = await fetch(path, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      });
      if (res.status === 401 && token) logout();
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw new Error(typeof body?.detail === "string" ? body.detail : `Ошибка ${res.status}`);
      }
      return res.status === 204 ? null : res.json();
    },
    [token, logout],
  );

  const load = useCallback(async () => {
    try {
      setItems(await api("/api/admin/appointments"));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [api]);

  useEffect(() => {
    if (token) load();
  }, [token, load]);

  const login = async (event: FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "Не удалось войти");
      sessionStorage.setItem(TOKEN_KEY, body.access_token);
      sessionStorage.setItem(ROLE_KEY, body.role);
      setRole(body.role);
      setToken(body.access_token);
      setPassword("");
    } catch (e) {
      setError(e instanceof TypeError ? "Сервер недоступен" : (e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const setStatus = async (id: number, status: string) => {
    try {
      await api(`/api/admin/appointments/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const remove = async (id: number) => {
    if (!confirm("Удалить заявку?")) return;
    try {
      await api(`/api/admin/appointments/${id}`, { method: "DELETE" });
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!token) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#f4f8f6] px-4">
        <form className="modal-card relative w-full max-w-sm space-y-4" onSubmit={login}>
          <span className="eyebrow">Клиника «Баланс»</span>
          <h1 className="text-2xl font-semibold text-[#183d37]">Вход для сотрудников</h1>
          <label className="field-label">
            Email
            <input className="field" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="field-label">
            Пароль
            <input className="field" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {error && <p className="text-sm text-[#b3412f]" role="alert">{error}</p>}
          <button className="primary-button w-full justify-center" disabled={loading} type="submit">
            {loading ? "Входим..." : "Войти"}
          </button>
          <a className="block text-center text-sm text-[#61716e]" href="/">← На сайт</a>
        </form>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f4f8f6] px-4 py-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-[#183d37]">Заявки на приём</h1>
            <p className="text-sm text-[#61716e]">Роль: {role} · всего: {items.length}</p>
          </div>
          <div className="flex gap-3">
            <button className="primary-button" onClick={load}>Обновить</button>
            <button className="primary-button" onClick={logout}>Выйти</button>
          </div>
        </header>
        {error && <p className="mb-4 text-sm text-[#b3412f]" role="alert">{error}</p>}
        <div className="overflow-x-auto rounded-2xl border border-[#dce6e2] bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-[#eef4f1] text-[#4b5f5b]">
              <tr>
                {["№", "Дата", "Имя", "Телефон", "Направление", "Статус", ""].map((h) => (
                  <th key={h} className="px-4 py-3 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 && (
                <tr><td className="px-4 py-8 text-center text-[#8b9997]" colSpan={7}>Заявок пока нет</td></tr>
              )}
              {items.map((a) => (
                <tr key={a.id} className="border-t border-[#e6eeea]">
                  <td className="px-4 py-3">{a.id}</td>
                  <td className="whitespace-nowrap px-4 py-3">{new Date(a.created_at).toLocaleString("ru-RU")}</td>
                  <td className="px-4 py-3">{a.name}</td>
                  <td className="whitespace-nowrap px-4 py-3"><a href={`tel:${a.phone}`}>{a.phone}</a></td>
                  <td className="px-4 py-3">{a.specialty ?? "—"}</td>
                  <td className="px-4 py-3">
                    <select className="field !py-1" value={a.status} onChange={(e) => setStatus(a.id, e.target.value)}>
                      {Object.entries(STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {role === "admin" && (
                      <button className="text-[#b3412f]" onClick={() => remove(a.id)}>Удалить</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}
