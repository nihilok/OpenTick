import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Flag, Lock, Trash2, Users, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { api, type Visibility } from "../api/client";
import type { components } from "../api/schema";
import { ConfirmDialog } from "./ConfirmDialog";
import { RepeatPicker, type RepeatRule } from "./RepeatPicker";
import * as s from "./TaskEditorModal.css";
import * as ui from "./ui.css";

type TaskItem = components["schemas"]["TaskResponse"];

const PRIORITY_OPTIONS: {
  key: "Q1" | "Q2" | "Q3" | "Q4";
  label: string;
  urgency: 0 | 1;
  importance: 0 | 1;
}[] = [
  { key: "Q1", label: "Q1", urgency: 1, importance: 1 },
  { key: "Q2", label: "Q2", urgency: 0, importance: 1 },
  { key: "Q3", label: "Q3", urgency: 1, importance: 0 },
  { key: "Q4", label: "Q4", urgency: 0, importance: 0 },
];

interface TaskEditorModalProps {
  task: TaskItem;
  onClose: () => void;
}

export function TaskEditorModal({ task, onClose }: TaskEditorModalProps) {
  const qc = useQueryClient();
  const [title, setTitle] = useState(task.title);
  const [notes, setNotes] = useState(task.notes);
  const [dueDate, setDueDate] = useState(task.due_date ?? "");
  const [dueTime, setDueTime] = useState(task.due_time ? task.due_time.slice(0, 5) : "");
  const [repeatRule, setRepeatRule] = useState<RepeatRule | null>(task.repeat_rule ?? null);
  const [urgency, setUrgency] = useState<0 | 1>(task.urgency === 1 ? 1 : 0);
  const [importance, setImportance] = useState<0 | 1>(task.importance === 1 ? 1 : 0);
  const [listId, setListId] = useState(task.list_id ?? "");
  const [assigneeId, setAssigneeId] = useState(task.assignee_id ?? "");
  const [visibility, setVisibility] = useState<Visibility>(task.visibility);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const listsQuery = useQuery({
    queryKey: ["lists"],
    queryFn: async () => {
      const { data, error } = await api.GET("/lists");
      if (error) throw error;
      return data;
    },
  });

  const membersQuery = useQuery({
    queryKey: ["household-members"],
    queryFn: async () => {
      const { data, error } = await api.GET("/household/members");
      if (error) throw error;
      return data;
    },
  });

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["tasks"] });
    void qc.invalidateQueries({ queryKey: ["matrix"] });
  };

  const saveTask = useMutation({
    mutationFn: async () => {
      const { error } = await api.PATCH("/tasks/{task_id}", {
        params: { path: { task_id: task.id } },
        body: {
          title: title.trim(),
          notes,
          due_date: dueDate || null,
          due_time: dueTime ? `${dueTime}:00` : null,
          repeat_rule: repeatRule,
          urgency,
          importance,
          list_id: listId || null,
          assignee_id: assigneeId || null,
          visibility,
        },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      invalidate();
      onClose();
    },
  });

  const deleteTask = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE("/tasks/{task_id}", {
        params: { path: { task_id: task.id } },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      invalidate();
      onClose();
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || saveTask.isPending) return;
    saveTask.mutate();
  }

  const lists = listsQuery.data ?? [];
  const members = membersQuery.data ?? [];
  const hasInboxList = lists.some((l) => l.name.trim().toLowerCase() === "inbox");

  return (
    <div
      className={s.backdrop}
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        className={s.sheet}
        role="dialog"
        aria-modal="true"
        aria-label="Edit task"
        onSubmit={handleSubmit}
      >
        <div className={s.header}>
          <h2 className={s.heading}>Edit task</h2>
          <button type="button" className={s.closeBtn} onClick={onClose} aria-label="Close">
            <X size={17} />
          </button>
        </div>

        <label className={s.field}>
          <span className={s.label}>Title</span>
          <input
            className={s.input}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </label>

        <label className={s.field}>
          <span className={s.label}>Notes</span>
          <textarea
            className={s.textarea}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional description..."
          />
        </label>

        <div className={s.field}>
          <span className={s.label}>Priority (Quadrant)</span>
          <div className={s.flagRow}>
            {PRIORITY_OPTIONS.map((opt) => {
              const active = urgency === opt.urgency && importance === opt.importance;
              return (
                <button
                  key={opt.key}
                  type="button"
                  className={s.flagBtn[opt.key]}
                  data-active={active}
                  onClick={() => {
                    setUrgency(opt.urgency);
                    setImportance(opt.importance);
                  }}
                >
                  <Flag size={13} fill={active ? "currentColor" : "none"} />
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className={s.row2}>
          <label className={s.field}>
            <span className={s.label}>Due date</span>
            <input
              type="date"
              className={s.input}
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
            />
          </label>
          <label className={s.field}>
            <span className={s.label}>Time</span>
            <input
              type="time"
              className={s.input}
              value={dueTime}
              onChange={(e) => setDueTime(e.target.value)}
            />
          </label>
        </div>

        <div className={s.field}>
          <span className={s.label}>Repeat</span>
          <RepeatPicker value={repeatRule} onChange={setRepeatRule} />
        </div>

        <div className={s.row2}>
          <label className={s.field}>
            <span className={s.label}>List</span>
            <select className={s.input} value={listId} onChange={(e) => setListId(e.target.value)}>
              {(!hasInboxList || listId === "") && <option value="">Inbox</option>}
              {lists.map((lst) => (
                <option key={lst.id} value={lst.id}>
                  {lst.name}
                </option>
              ))}
            </select>
          </label>
          <label className={s.field}>
            <span className={s.label}>Assignee</span>
            <select
              className={s.input}
              value={assigneeId}
              onChange={(e) => setAssigneeId(e.target.value)}
            >
              <option value="">Me (default)</option>
              {members.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.display_name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className={s.field}>
          <span className={s.label}>Visibility</span>
          <div className={s.visRow}>
            <button
              type="button"
              className={s.visBtn}
              data-active={visibility === "household"}
              onClick={() => setVisibility("household")}
            >
              <Users size={13} /> Household
            </button>
            <button
              type="button"
              className={s.visBtn}
              data-active={visibility === "private"}
              onClick={() => setVisibility("private")}
            >
              <Lock size={13} /> Private
            </button>
          </div>
        </div>

        <p className={s.syncHint}>
          Household edits automatically sync back to Skylight via the outbox.
        </p>

        <div className={s.footer}>
          <button
            type="button"
            className={s.deleteBtn}
            onClick={() => setConfirmDelete(true)}
            disabled={deleteTask.isPending}
          >
            <Trash2 size={14} />
            Delete
          </button>
          <div className={s.footerRight}>
            <button type="button" className={ui.ghostBtn} onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className={ui.primaryBtn}
              disabled={!title.trim() || saveTask.isPending}
            >
              Save
            </button>
          </div>
        </div>
      </form>

      {confirmDelete && (
        <ConfirmDialog
          title="Delete task?"
          message={`"${task.title}" will be permanently deleted${task.visibility === "household" ? " (including from Skylight)" : ""}.`}
          isPending={deleteTask.isPending}
          onCancel={() => setConfirmDelete(false)}
          onConfirm={() => deleteTask.mutate()}
        />
      )}
    </div>
  );
}
