import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";
import { requestsApi, suppliersApi, type TransitionPayload } from "../api/endpoints";
import type { PurchaseRequest } from "../api/types";
import type { TransitionDef } from "../lib/transitions";

interface Pending {
  request: PurchaseRequest;
  def: TransitionDef;
}

interface TransitionApi {
  perform: (request: PurchaseRequest, def: TransitionDef) => void;
  busy: boolean;
}

const Ctx = createContext<TransitionApi | undefined>(undefined);

export function TransitionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<Pending | null>(null);
  const [field, setField] = useState("");

  const mutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: TransitionPayload }) =>
      requestsApi.transition(id, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["requests"] });
    },
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : "Не удалось выполнить переход";
      window.alert(msg);
    },
  });

  const run = useCallback(
    (id: number, payload: TransitionPayload) => {
      mutation.mutate({ id, payload });
    },
    [mutation],
  );

  const perform = useCallback(
    (request: PurchaseRequest, def: TransitionDef) => {
      if (def.needsReason || def.needsSupplier) {
        setField("");
        setPending({ request, def });
        return;
      }
      run(request.id, { action: def.action });
    },
    [run],
  );

  const confirm = () => {
    if (!pending) return;
    const { request, def } = pending;
    const payload: TransitionPayload = { action: def.action };
    if (def.needsReason) {
      if (!field.trim()) return;
      payload.rejection_reason = field.trim();
    }
    if (def.needsSupplier) {
      const id = Number(field);
      if (!id) return;
      payload.supplier_id = id;
    }
    run(request.id, payload);
    setPending(null);
  };

  return (
    <Ctx.Provider value={{ perform, busy: mutation.isPending }}>
      {children}
      {pending && (
        <Modal
          def={pending.def}
          value={field}
          onChange={setField}
          onCancel={() => setPending(null)}
          onConfirm={confirm}
        />
      )}
    </Ctx.Provider>
  );
}

function Modal({
  def,
  value,
  onChange,
  onCancel,
  onConfirm,
}: {
  def: TransitionDef;
  value: string;
  onChange: (v: string) => void;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const suppliers = useQuery({
    queryKey: ["suppliers", ""],
    queryFn: () => suppliersApi.list(),
    enabled: def.needsSupplier,
  });

  return (
    <div className="modal-backdrop" onClick={onCancel}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h3>{def.label}</h3>
        {def.needsReason && (
          <textarea
            autoFocus
            placeholder="Причина отклонения"
            value={value}
            onChange={(e) => onChange(e.target.value)}
          />
        )}
        {def.needsSupplier && (
          <select value={value} onChange={(e) => onChange(e.target.value)}>
            <option value="">— выберите поставщика —</option>
            {suppliers.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} (ИНН {s.inn})
              </option>
            ))}
          </select>
        )}
        <div className="modal-actions">
          <button onClick={onCancel}>Отмена</button>
          <button className="primary" onClick={onConfirm}>
            Подтвердить
          </button>
        </div>
      </div>
    </div>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useTransitions(): TransitionApi {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useTransitions must be used within TransitionProvider");
  return ctx;
}
