import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lock } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import * as ui from "../components/ui.css";
import { playTaskCompleteSound } from "../theme/sound";
import * as s from "./MatrixView.css";
import { formatShortDate } from "./quickAddParser";

const QUADRANTS = [
  { key: "Q1", title: "Do First", sub: "Urgent & important" },
  { key: "Q2", title: "Schedule", sub: "Important, not urgent" },
  { key: "Q3", title: "Delegate", sub: "Urgent, not important" },
  { key: "Q4", title: "Backlog", sub: "Low priority" },
] as const;

export function MatrixView() {
  const qc = useQueryClient();
  const [completingIds, setCompletingIds] = useState<Set<string>>(() => new Set());
  const matrixQuery = useQuery({
    queryKey: ["matrix"],
    queryFn: async () => {
      const { data, error } = await api.GET("/matrix");
      if (error) throw error;
      return data;
    },
  });

  const completeTask = useMutation({
    mutationFn: async (taskId: string) => {
      const { error } = await api.PATCH("/tasks/{task_id}", {
        params: { path: { task_id: taskId } },
        body: { status: "done" },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["matrix"] });
      void qc.invalidateQueries({ queryKey: ["tasks"] });
    },
  });

  function handleComplete(taskId: string) {
    if (completingIds.has(taskId)) return;
    playTaskCompleteSound();
    setCompletingIds((prev) => new Set(prev).add(taskId));
    window.setTimeout(() => {
      completeTask.mutate(taskId);
      window.setTimeout(() => {
        setCompletingIds((prev) => {
          const next = new Set(prev);
          next.delete(taskId);
          return next;
        });
      }, 260);
    }, 360);
  }

  const matrix = matrixQuery.data;

  return (
    <div>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Matrix</h1>
          <p className={ui.subtitle}>Open tasks bucketed by priority quadrant.</p>
        </div>
      </header>

      <div className={s.grid}>
        {QUADRANTS.map(({ key, title, sub }) => {
          const items = matrix?.[key] ?? [];
          return (
            <section key={key} className={s.quadrant} aria-label={`${key} ${title}`}>
              <div className={s.qHeader}>
                <div className={s.qTitleGroup}>
                  <span className={s.qDot[key]} aria-hidden="true" />
                  <span className={s.qTitle[key]}>{title}</span>
                  <span className={s.qSub}>{sub}</span>
                </div>
                <span className={s.qCount}>{items.length}</span>
              </div>

              {matrixQuery.isLoading ? (
                <div className={s.emptyPane}>Loading…</div>
              ) : items.length === 0 ? (
                <div className={s.emptyPane}>No tasks</div>
              ) : (
                <div className={s.itemList}>
                  {items.map((task) => {
                    const isCompleting = completingIds.has(task.id);
                    return (
                      <div key={task.id} className={s.item} data-completing={isCompleting}>
                        <button
                          type="button"
                          className={s.checkCircle[key]}
                          data-done={isCompleting}
                          aria-label={`Complete ${task.title}`}
                          onClick={() => handleComplete(task.id)}
                        >
                          {isCompleting && (
                            <span className={s.checkIcon}>
                              <Check size={11} strokeWidth={3} />
                            </span>
                          )}
                        </button>
                        <span className={s.itemTitle} data-done={isCompleting} title={task.title}>
                          {task.title}
                        </span>
                        {task.visibility === "private" && (
                          <span className={s.lockIcon} title="Private">
                            <Lock size={12} />
                          </span>
                        )}
                        {task.due_date && (
                          <span className={s.rightDate}>{formatShortDate(task.due_date)}</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
