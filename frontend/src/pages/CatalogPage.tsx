import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";
import { materialsApi, suppliersApi } from "../api/endpoints";
import { useAuth } from "../auth/AuthContext";

export function CatalogPage() {
  return (
    <section>
      <div className="page-head">
        <h1>Справочники</h1>
      </div>
      <div className="catalog">
        <MaterialsPanel />
        <SuppliersPanel />
      </div>
    </section>
  );
}

function MaterialsPanel() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: ["materials", ""],
    queryFn: () => materialsApi.list(),
  });
  const [form, setForm] = useState({ name: "", unit: "", category: "", base_price: "" });
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      materialsApi.create({
        name: form.name,
        unit: form.unit,
        category: form.category,
        base_price: form.base_price,
        is_active: true,
      }),
    onSuccess: () => {
      setForm({ name: "", unit: "", category: "", base_price: "" });
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["materials"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Ошибка"),
  });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };

  return (
    <div className="card">
      <h2>Номенклатура</h2>
      <table className="grid">
        <thead>
          <tr>
            <th>Название</th>
            <th>Ед.</th>
            <th>Категория</th>
            <th>Цена</th>
            <th>Активен</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((m) => (
            <tr key={m.id} className={m.is_active ? "" : "inactive"}>
              <td>{m.name}</td>
              <td>{m.unit}</td>
              <td>{m.category}</td>
              <td>{m.base_price}</td>
              <td>{m.is_active ? "да" : "нет"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {user?.role === "approver" && (
        <form className="inline-form" onSubmit={onSubmit}>
          <input placeholder="Название" value={form.name} required onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input placeholder="Ед." value={form.unit} required onChange={(e) => setForm({ ...form, unit: e.target.value })} />
          <input placeholder="Категория" value={form.category} required onChange={(e) => setForm({ ...form, category: e.target.value })} />
          <input placeholder="Цена" type="number" min="0" step="0.01" value={form.base_price} required onChange={(e) => setForm({ ...form, base_price: e.target.value })} />
          <button className="primary" type="submit" disabled={mutation.isPending}>
            Добавить
          </button>
          {error && <span className="error">{error}</span>}
        </form>
      )}
    </div>
  );
}

function SuppliersPanel() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: ["suppliers", ""],
    queryFn: () => suppliersApi.list(),
  });
  const [form, setForm] = useState({ name: "", inn: "", contact_person: "", phone: "" });
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      suppliersApi.create({
        name: form.name,
        inn: form.inn,
        contact_person: form.contact_person || null,
        phone: form.phone || null,
      }),
    onSuccess: () => {
      setForm({ name: "", inn: "", contact_person: "", phone: "" });
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["suppliers"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Ошибка"),
  });

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };

  return (
    <div className="card">
      <h2>Поставщики</h2>
      <table className="grid">
        <thead>
          <tr>
            <th>Название</th>
            <th>ИНН</th>
            <th>Контакт</th>
            <th>Телефон</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((s) => (
            <tr key={s.id}>
              <td>{s.name}</td>
              <td>{s.inn}</td>
              <td>{s.contact_person ?? "—"}</td>
              <td>{s.phone ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {user?.role === "approver" && (
        <form className="inline-form" onSubmit={onSubmit}>
          <input placeholder="Название" value={form.name} required onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input placeholder="ИНН (10/12 цифр)" value={form.inn} required onChange={(e) => setForm({ ...form, inn: e.target.value })} />
          <input placeholder="Контактное лицо" value={form.contact_person} onChange={(e) => setForm({ ...form, contact_person: e.target.value })} />
          <input placeholder="Телефон" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <button className="primary" type="submit" disabled={mutation.isPending}>
            Добавить
          </button>
          {error && <span className="error">{error}</span>}
        </form>
      )}
    </div>
  );
}
