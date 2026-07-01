import {
  DndContext,
  useDraggable,
  useDroppable,
  type DragEndEvent,
} from "@dnd-kit/core";
import { useQuery } from "@tanstack/react-query";

import { requestsApi } from "../api/endpoints";
import type { PurchaseRequest, RequestStatus } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useTransitions } from "../components/TransitionProvider";
import {
  KANBAN_STATUSES,
  STATUS_LABELS,
  transitionBetween,
} from "../lib/transitions";

function total(r: PurchaseRequest): string {
  return r.items.reduce((acc, i) => acc + Number(i.line_total), 0).toFixed(2);
}

function Card({ request }: { request: PurchaseRequest }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } =
    useDraggable({ id: String(request.id) });
  const style = transform
    ? { transform: `translate(${transform.x}px, ${transform.y}px)` }
    : undefined;
  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`kanban-card${isDragging ? " dragging" : ""}`}
      {...listeners}
      {...attributes}
    >
      <div className="kanban-card-id">Заявка #{request.id}</div>
      <div className="muted small">
        {request.items.length} поз. · {total(request)} ₽
      </div>
      {request.comment && <div className="small ellipsis">{request.comment}</div>}
    </div>
  );
}

function Column({
  status,
  requests,
}: {
  status: RequestStatus;
  requests: PurchaseRequest[];
}) {
  const { setNodeRef, isOver } = useDroppable({ id: status });
  return (
    <div ref={setNodeRef} className={`kanban-col${isOver ? " over" : ""}`}>
      <div className="kanban-col-head">
        {STATUS_LABELS[status]} <span className="count">{requests.length}</span>
      </div>
      {requests.map((r) => (
        <Card key={r.id} request={r} />
      ))}
    </div>
  );
}

export function KanbanPage() {
  const { user } = useAuth();
  const { perform } = useTransitions();
  const { data } = useQuery({
    queryKey: ["requests", { status: "", q: "" }],
    queryFn: () => requestsApi.list(),
  });

  const onDragEnd = (event: DragEndEvent) => {
    if (!event.over || !data || !user) return;
    const request = data.find((r) => String(r.id) === String(event.active.id));
    if (!request) return;
    const to = event.over.id as RequestStatus;
    if (to === request.status) return;

    const def = transitionBetween(request.status, to);
    if (!def) {
      window.alert(`Переход из «${STATUS_LABELS[request.status]}» в «${STATUS_LABELS[to]}» недопустим`);
      return;
    }
    if (def.role !== user.role) {
      window.alert(`Это действие выполняет роль «${def.role}»`);
      return;
    }
    perform(request, def);
  };

  const byStatus = (status: RequestStatus) =>
    data?.filter((r) => r.status === status) ?? [];

  return (
    <section>
      <div className="page-head">
        <h1>Канбан-доска</h1>
        <span className="muted small">
          Перетащите карточку в соседнюю колонку, чтобы сменить статус
        </span>
      </div>
      <DndContext onDragEnd={onDragEnd}>
        <div className="kanban">
          {KANBAN_STATUSES.map((status) => (
            <Column key={status} status={status} requests={byStatus(status)} />
          ))}
        </div>
      </DndContext>
    </section>
  );
}
