import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { requestsApi } from "../api/endpoints";
import type { PurchaseRequest, RequestStatus } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { RequestActions } from "../components/RequestActions";
import { StatusBadge } from "../components/StatusBadge";
import { STATUS_LABELS } from "../lib/transitions";

function total(request: PurchaseRequest): string {
  const sum = request.items.reduce((acc, i) => acc + Number(i.line_total), 0);
  return sum.toFixed(2);
}

export function RequestsPage() {
  const { user } = useAuth();
  const [status, setStatus] = useState<RequestStatus | "">("");
  const [q, setQ] = useState("");

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["requests", { status, q }],
    queryFn: () => requestsApi.list({ status, q }),
  });

  return (
    <section>
      <div className="page-head">
        <h1>Заявки на закупку</h1>
        {user?.role === "requester" && (
          <Link className="button primary" to="/requests/new">
            + Создать заявку
          </Link>
        )}
      </div>

      <div className="filters">
        <input
          placeholder="Поиск по комментарию…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value as RequestStatus | "")}
        >
          <option value="">Все статусы</option>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {isLoading && <p>Загрузка…</p>}
      {isError && <p className="error">{(error as Error).message}</p>}

      {data && (
        <table className="grid">
          <thead>
            <tr>
              <th>#</th>
              <th>Статус</th>
              <th>Позиций</th>
              <th>Сумма</th>
              <th>Поставщик</th>
              <th>Комментарий</th>
              <th>Действия</th>
            </tr>
          </thead>
          <tbody>
            {data.length === 0 && (
              <tr>
                <td colSpan={7} className="muted">
                  Нет заявок
                </td>
              </tr>
            )}
            {data.map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td>
                <td>
                  <StatusBadge status={r.status} />
                </td>
                <td>{r.items.length}</td>
                <td>{total(r)}</td>
                <td>{r.order?.supplier?.name ?? "—"}</td>
                <td className="ellipsis">{r.comment ?? "—"}</td>
                <td>
                  <RequestActions request={r} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
