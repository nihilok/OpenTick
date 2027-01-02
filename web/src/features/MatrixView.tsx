import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lock } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { TaskEditorModal } from "../components/TaskEditorModal";
import * as ui from "../components/ui.css";
import { playTaskCompleteSound } from "../theme/sound";
import * as s from "./MatrixView.css";
import { formatShortDate } from "./quickAddParser";

type QuadrantKey = "Q1" | "Q2" | "Q3" | "Q4";
type TaskItem = components["schemas"]["TaskResponse"];

const QUADRANTS: {
  key: QuadrantKey;
  title: string;
  sub: string;
  urgency: 0 | 1;
  importance: 0 | 1;
}[] = [
  { key: "Q1", title: "Do First", sub: "Urgent & important", urgency: 1, importance: 1 },
  { key: "Q2", title: "Schedule", sub: "Important, not urgent", urgency: 0, importance: 1 },
  { key: "Q3", title: "Delegate", sub: "Urgent, not important", urgency: 1, importance: 0 },
  { key: "Q4", title: "Backlog", sub: "Low priority", urgency: 0, importance: 0 },
];

export function MatrixView() {
  const qc = useQueryClient();
  const [completingIds, setCompletingIds] = useState<Set<string>>(() => new Set());
  const [editingTask, setEditingTask] = useState<TaskItem | null>(null);
  const [dragTaskId, setDragTaskId] = useState<string | null>(null);
  const [dropQuadrant, setDropQuadrant] = useState<QuadrantKey | null>(null);

  const matrixQuery = useQuery({
    queryKey: ["matrix"],
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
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

  const moveQuadrant = useMutation({
    mutationFn: async ({
      taskId,
      urgency,
      importance,
    }: {
      taskId: string;
      urgency: 0 | 1;
      importance: 0 | 1;
    }) => {
      const { error } = await api.PATCH("/tasks/{task_id}", {
        params: { path: { task_id: taskId } },
        body: { urgency, importance },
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
          <p className={ui.subtitle}>
            Drag between quadrants or tap any task to edit priority, time, or details.
          </p>
        </div>
      </header>

      <div className={s.grid}>
        {QUADRANTS.map(({ key, title, sub, urgency, importance }) => {
          const items = matrix?.[key] ?? [];
          return (
            <section
              key={key}
              className={s.quadrant}
              data-drop-target={dropQuadrant === key}
              aria-label={`${key} ${title}`}
              onDragOver={(e) => {
                if (!dragTaskId) return;
                e.preventDefault();
                setDropQuadrant(key);
              }}
              onDragLeave={() => {
                if (dropQuadrant === key) setDropQuadrant(null);
              }}
              onDrop={(e) => {
                e.preventDefault();
                const droppedId = e.dataTransfer.getData("text/plain") || dragTaskId;
                setDropQuadrant(null);
                setDragTaskId(null);
                if (droppedId) {
                  moveQuadrant.mutate({ taskId: droppedId, urgency, importance });
                }
              }}
            >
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
                      <div
                        key={task.id}
                        className={s.item}
                        data-completing={isCompleting}
                        draggable
                        onDragStart={(e) => {
                          setDragTaskId(task.id);
                          e.dataTransfer.setData("text/plain", task.id);
                          e.dataTransfer.effectAllowed = "move";
                        }}
                        onDragEnd={() => {
                          setDragTaskId(null);
                          setDropQuadrant(null);
                        }}
                      >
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
                        <span
                          className={s.itemTitle}
                          data-done={isCompleting}
                          title={task.title}
                          role="button"
                          tabIndex={0}
                          style={{ cursor: "pointer" }}
                          onClick={() => setEditingTask(task)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              setEditingTask(task);
                            }
                          }}
                        >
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

      {editingTask && <TaskEditorModal task={editingTask} onClose={() => setEditingTask(null)} />}
    </div>
  );
}
