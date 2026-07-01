import { useAuth } from "../auth/AuthContext";
import type { PurchaseRequest } from "../api/types";
import { actionsFor } from "../lib/transitions";
import { useTransitions } from "./TransitionProvider";

export function RequestActions({ request }: { request: PurchaseRequest }) {
  const { user } = useAuth();
  const { perform, busy } = useTransitions();
  if (!user) return null;

  const actions = actionsFor(request.status, user.role);
  if (actions.length === 0) return <span className="muted">—</span>;

  return (
    <div className="actions">
      {actions.map((def) => (
        <button
          key={def.action}
          disabled={busy}
          onClick={() => perform(request, def)}
        >
          {def.label}
        </button>
      ))}
    </div>
  );
}
