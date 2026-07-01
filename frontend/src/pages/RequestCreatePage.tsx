import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";
import { materialsApi, requestsApi } from "../api/endpoints";
import type { NewRequestItem } from "../api/types";

interface DraftItem {
  material_id: string;
  quantity: string;
  expected_price: string;
}

const EMPTY_ITEM: DraftItem = { material_id: "", quantity: "", expected_price: "" };

export function RequestCreatePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [comment, setComment] = useState("");
  const [items, setItems] = useState<DraftItem[]>([{ ...EMPTY_ITEM }]);
  const [error, setError] = useState<string | null>(null);

  const materials = useQuery({
    queryKey: ["materials", ""],
    queryFn: () => materialsApi.list(),
  });

  const mutation = useMutation({
    mutationFn: (body: { comment?: string; items: NewRequestItem[] }) =>
      requestsApi.create(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["requests"] });
      navigate("/requests");
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Ошибка создания"),
  });

  const updateItem = (idx: number, patch: Partial<DraftItem>) =>
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, ...patch } : it)));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const parsed = items
      .filter((it) => it.material_id)
      .map<NewRequestItem>((it) => ({
        material_id: Number(it.material_id),
        quantity: it.quantity,
        expected_price: it.expected_price,
      }));
    if (parsed.length === 0) {
      setError("Добавьте хотя бы одну позицию");
      return;
    }
    mutation.mutate({ comment: comment || undefined, items: parsed });
  };

  return (
    <section>
      <div className="page-head">
        <h1>Новая заявка</h1>
      </div>
      <form className="card" onSubmit={onSubmit}>
        <label>
          Комментарий
          <input value={comment} onChange={(e) => setComment(e.target.value)} />
        </label>

        <h3>Позиции</h3>
        <table className="grid">
          <thead>
            <tr>
              <th>Материал</th>
              <th>Кол-во</th>
              <th>Ожид. цена</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((it, idx) => (
              <tr key={idx}>
                <td>
                  <select
                    value={it.material_id}
                    onChange={(e) => updateItem(idx, { material_id: e.target.value })}
                  >
                    <option value="">— материал —</option>
                    {materials.data?.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} ({m.unit})
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <input
                    type="number"
                    min="0"
                    step="0.001"
                    value={it.quantity}
                    onChange={(e) => updateItem(idx, { quantity: e.target.value })}
                  />
                </td>
                <td>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={it.expected_price}
                    onChange={(e) => updateItem(idx, { expected_price: e.target.value })}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    onClick={() => setItems((p) => p.filter((_, i) => i !== idx))}
                    disabled={items.length === 1}
                  >
                    ✕
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <button type="button" onClick={() => setItems((p) => [...p, { ...EMPTY_ITEM }])}>
          + Добавить позицию
        </button>

        {error && <p className="error">{error}</p>}
        <div className="form-actions">
          <button type="button" onClick={() => navigate("/requests")}>
            Отмена
          </button>
          <button className="primary" type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Сохранение…" : "Создать"}
          </button>
        </div>
      </form>
    </section>
  );
}
