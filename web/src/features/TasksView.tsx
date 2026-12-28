import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lock, Plus, Trash2, Users } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api, type TaskStatus, type Visibility } from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./TasksView.css";

const PRIORITY_OPTIONS: { label: string; urgency: 0 | 1; importance: 0 | 1 }[] = [
  { label: "Q1 · Urgent & Important", urgency: 1, importance: 1 },
  { label: "Q2 · Important", urgency: 0, importance: 1 },
  { label: "Q3 · Urgent", urgency: 1, importance: 0 },
  { label: "Q4 · Low", urgency: 0, importance: 0 },
];

export function TasksView() {
  const qc = useQueryClient();
  const [selectedListId, setSelectedListId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "all">("open");

  const [title, setTitle] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("household");
  const [assigneeId, setAssigneeId] = useState<string>("");
  const [priorityIdx, setPriorityIdx] = useState(1);

  const membersQuery = useQuery({
    queryKey: ["household-members"],
    queryFn: async () => {
      const { data, error } = await api.GET("/household/members");
      if (error) throw error;
      return data;
    },
  });

  const listsQuery = useQuery({
    queryKey: ["lists"],
    queryFn: async () => {
      const { data, error } = await api.GET("/lists");
      if (error) throw error;
      return data;
    },
  });

  const tasksQuery = useQuery({
    queryKey: ["tasks", selectedListId, statusFilter],
    queryFn: async () => {
      const { data, error } = await api.GET("/tasks", {
        params: {
          query: {
            ...(selectedListId ? { list_id: selectedListId } : {}),
            ...(statusFilter !== "all" ? { status: statusFilter } : {}),
          },
        },
      });
      if (error) throw error;
      return data;
    },
  });

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["tasks"] });
    void qc.invalidateQueries({ queryKey: ["matrix"] });
  };

  const createTask = useMutation({
    mutationFn: async () => {
      const prio = PRIORITY_OPTIONS[priorityIdx] ?? PRIORITY_OPTIONS[3];
      const { data, error } = await api.POST("/tasks", {
        body: {
          title: title.trim(),
          notes: "",
          status: "open",
          list_id: selectedListId,
          assignee_id: assigneeId || null,
          visibility,
          urgency: prio.urgency,
          importance: prio.importance,
          due_date: dueDate || null,
        },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      setTitle("");
      setDueDate("");
      invalidate();
    },
  });

  const toggleDone = useMutation({
    mutationFn: async (task: { id: string; status: TaskStatus }) => {
      const nextStatus: TaskStatus = task.status === "done" ? "open" : "done";
      const { error } = await api.PATCH("/tasks/{task_id}", {
        params: { path: { task_id: task.id } },
        body: { status: nextStatus },
      });
      if (error) throw error;
    },
    onSuccess: invalidate,
  });

  const deleteTask = useMutation({
    mutationFn: async (taskId: string) => {
      const { error } = await api.DELETE("/tasks/{task_id}", {
        params: { path: { task_id: taskId } },
      });
      if (error) throw error;
    },
    onSuccess: invalidate,
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    createTask.mutate();
  }

  const members = membersQuery.data ?? [];
  const lists = listsQuery.data ?? [];
  const tasks = tasksQuery.data ?? [];
  const listNameById = new Map(lists.map((l) => [l.id, l.name]));
  const memberNameById = new Map(members.map((m) => [m.user_id, m.display_name]));

  return (
    <div>
      <header className={ui.pageHeader}>
        <div>
          <h1 className={ui.title}>Tasks</h1>
          <p className={ui.subtitle}>
            Household tasks sync to Skylight & Google Calendar; private tasks stay local.
          </p>
        </div>
      </header>

      <form className={`${ui.card} ${s.composer}`} onSubmit={handleSubmit}>
        <div className={s.composerRow}>
          <input
            className={`${ui.input} ${s.composerTitle}`}
            placeholder="Add a task..."
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <button
            type="submit"
            className={ui.primaryBtn}
            disabled={!title.trim() || createTask.isPending}
          >
            <Plus size={15} />
            Add task
          </button>
        </div>
        <div className={s.composerRow}>
          <input
            type="date"
            className={ui.input}
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
            aria-label="Due date"
          />
          <select
            className={ui.input}
            value={priorityIdx}
            onChange={(e) => setPriorityIdx(Number(e.target.value))}
            aria-label="Priority"
          >
            {PRIORITY_OPTIONS.map((opt, idx) => (
              <option key={opt.label} value={idx}>
                {opt.label}
              </option>
            ))}
          </select>
          <select
            className={ui.input}
            value={assigneeId}
            onChange={(e) => setAssigneeId(e.target.value)}
            aria-label="Assignee"
          >
            <option value="">Assignee: Me (default)</option>
            {members.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.display_name}
              </option>
            ))}
          </select>
          <select
            className={ui.input}
            value={visibility}
            onChange={(e) => setVisibility(e.target.value as Visibility)}
            aria-label="Visibility"
          >
            <option value="household">Household (syncs)</option>
            <option value="private">Private (local only)</option>
          </select>
        </div>
      </form>

      <div className={s.toolbar}>
        <div className={ui.pillRow}>
          <button
            type="button"
            className={ui.pill}
            data-active={selectedListId === null}
            onClick={() => setSelectedListId(null)}
          >
            All lists
          </button>
          {lists.map((lst) => (
            <button
              key={lst.id}
              type="button"
              className={ui.pill}
              data-active={selectedListId === lst.id}
              onClick={() => setSelectedListId(lst.id)}
            >
              {lst.name}
            </button>
          ))}
        </div>

        <div className={ui.pillRow}>
          {(["open", "done", "all"] as const).map((st) => (
            <button
              key={st}
              type="button"
              className={ui.pill}
              data-active={statusFilter === st}
              onClick={() => setStatusFilter(st)}
            >
              {st === "all" ? "All" : st === "open" ? "Open" : "Done"}
            </button>
          ))}
        </div>
      </div>

      <div className={s.list}>
        {tasksQuery.isLoading ? (
          <div className={ui.emptyState}>Loading tasks…</div>
        ) : tasks.length === 0 ? (
          <div className={ui.emptyState}>No tasks match this filter.</div>
        ) : (
          tasks.map((task) => {
            const isDone = task.status === "done";
            return (
              <div key={task.id} className={s.row}>
                <button
                  type="button"
                  className={s.checkBtn}
                  data-done={isDone}
                  aria-label={isDone ? "Reopen task" : "Complete task"}
                  onClick={() => toggleDone.mutate({ id: task.id, status: task.status })}
                >
                  {isDone && <Check size={12} strokeWidth={3} />}
                </button>
                <div className={s.body}>
                  <span className={s.taskTitle} data-done={isDone}>
                    {task.title}
                  </span>
                  <div className={s.metaRow}>
                    <span className={ui.quadrantBadge[task.eisenhower_quadrant]}>
                      {task.eisenhower_quadrant}
                    </span>
                    <span className={ui.badgeMuted}>
                      {task.visibility === "private" ? (
                        <>
                          <Lock size={10} /> Private
                        </>
                      ) : (
                        <>
                          <Users size={10} /> Household
                        </>
                      )}
                    </span>
                    {task.list_id && listNameById.get(task.list_id) && (
                      <span className={ui.badgeMuted}>
                        {listNameById.get(task.list_id)}
                      </span>
                    )}
                    {task.assignee_id && memberNameById.get(task.assignee_id) && (
                      <span className={ui.badgeMuted}>
                        {memberNameById.get(task.assignee_id)}
                      </span>
                    )}
                    {task.due_date && (
                      <span className={ui.badgeMuted}>{task.due_date}</span>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  className={s.delBtn}
                  aria-label="Delete task"
                  onClick={() => deleteTask.mutate(task.id)}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
