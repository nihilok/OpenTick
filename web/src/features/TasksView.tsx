import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Calendar,
  Check,
  ChevronDown,
  Flag,
  Hash,
  Lock,
  Plus,
  SlidersHorizontal,
  Trash2,
  Users,
} from "lucide-react";
import { type FormEvent, type KeyboardEvent, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api, type TaskStatus, type Visibility } from "../api/client";
import type { components } from "../api/schema";
import { ListManagerModal } from "../components/ListManagerModal";
import { TaskEditorModal } from "../components/TaskEditorModal";
import * as ui from "../components/ui.css";
import { playTaskCompleteSound } from "../theme/sound";
import { formatShortDate, formatShortTime, parseQuickAdd } from "./quickAddParser";
import * as s from "./TasksView.css";

const PRIORITY_OPTIONS: {
  key: "Q1" | "Q2" | "Q3" | "Q4";
  label: string;
  urgency: 0 | 1;
  importance: 0 | 1;
}[] = [
  { key: "Q1", label: "Q1 · Urgent & Important", urgency: 1, importance: 1 },
  { key: "Q2", label: "Q2 · Important", urgency: 0, importance: 1 },
  { key: "Q3", label: "Q3 · Urgent", urgency: 1, importance: 0 },
  { key: "Q4", label: "Q4 · Low", urgency: 0, importance: 0 },
];

function addDaysIso(offsetDays: number): string {
  const now = new Date();
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offsetDays);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export function TasksView() {
  const qc = useQueryClient();
  const [selectedListId, setSelectedListId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "all">("open");

  const [rawInput, setRawInput] = useState("");
  const [notes, setNotes] = useState("");
  const [showNotes, setShowNotes] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [focused, setFocused] = useState(false);
  const [completingIds, setCompletingIds] = useState<Set<string>>(() => new Set());
  const [justDoneIds, setJustDoneIds] = useState<Set<string>>(() => new Set());
  const [editingTask, setEditingTask] = useState<components["schemas"]["TaskResponse"] | null>(
    null,
  );
  const [listManagerOpen, setListManagerOpen] = useState(false);

  const [dueDateOverride, setDueDateOverride] = useState<string | null>(null);
  const [dueTimeOverride, setDueTimeOverride] = useState<string | null>(null);
  const [priorityOverride, setPriorityOverride] = useState<number | null>(null);
  const [listOverride, setListOverride] = useState<string | null | undefined>(undefined);
  const [visibility, setVisibility] = useState<Visibility>("household");
  const [assigneeId, setAssigneeId] = useState<string>("");

  const composerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const highlightRef = useRef<HTMLDivElement>(null);
  const notesRef = useRef<HTMLTextAreaElement>(null);

  function syncScroll() {
    if (highlightRef.current && inputRef.current) {
      highlightRef.current.scrollLeft = inputRef.current.scrollLeft;
    }
  }

  useLayoutEffect(() => {
    syncScroll();
  }, [rawInput]);

  useEffect(() => {
    if (!menuOpen) return;
    function handleOutside(e: MouseEvent) {
      if (composerRef.current && !composerRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [menuOpen]);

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

  const tagsQuery = useQuery({
    queryKey: ["tags"],
    queryFn: async () => {
      const { data, error } = await api.GET("/tags");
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

  const parsed = useMemo(() => parseQuickAdd(rawInput), [rawInput]);

  const members = membersQuery.data ?? [];
  const lists = listsQuery.data ?? [];
  const tags = tagsQuery.data ?? [];
  const tasks = tasksQuery.data ?? [];
  const inboxList = lists.find((l) => l.name.trim().toLowerCase() === "inbox") ?? null;
  const listNameById = new Map(lists.map((l) => [l.id, l.name]));
  const listById = new Map(lists.map((l) => [l.id, l]));
  const memberNameById = new Map(members.map((m) => [m.user_id, m.display_name]));

  const defaultListId = selectedListId ?? inboxList?.id ?? null;
  const effectiveListId = listOverride === undefined ? defaultListId : listOverride;
  const effectiveDueTime = dueTimeOverride ?? parsed.dueTime;
  const effectiveDueDate =
    dueDateOverride ?? parsed.dueDate ?? (effectiveDueTime ? addDaysIso(0) : null);
  const effectivePriorityIdx = priorityOverride ?? parsed.priorityIdx ?? 1;
  const effectivePriority = PRIORITY_OPTIONS[effectivePriorityIdx] ?? PRIORITY_OPTIONS[3];
  const destinationLabel = effectiveListId
    ? (listNameById.get(effectiveListId) ?? "Inbox")
    : "Inbox";

  const matchingTags = useMemo(() => {
    if (parsed.activeTagQuery === null) return [];
    const q = parsed.activeTagQuery.toLowerCase();
    return tags
      .filter((t) => t.name.toLowerCase().includes(q))
      .slice(0, 6);
  }, [parsed.activeTagQuery, tags]);

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["tasks"] });
    void qc.invalidateQueries({ queryKey: ["matrix"] });
    void qc.invalidateQueries({ queryKey: ["tags"] });
  };

  const createTask = useMutation({
    mutationFn: async () => {
      const existingByName = new Map(tags.map((t) => [t.name.toLowerCase(), t.id]));
      const tagIds: string[] = [];

      for (const name of parsed.tagNames) {
        const existingId = existingByName.get(name.toLowerCase());
        if (existingId) {
          tagIds.push(existingId);
        } else {
          const { data: createdTag } = await api.POST("/tags", {
            body: { name },
          });
          if (createdTag?.id) {
            tagIds.push(createdTag.id);
          }
        }
      }

      const { data, error } = await api.POST("/tasks", {
        body: {
          title: parsed.cleanTitle,
          notes: notes.trim(),
          status: "open",
          list_id: effectiveListId,
          assignee_id: assigneeId || null,
          visibility,
          urgency: effectivePriority.urgency,
          importance: effectivePriority.importance,
          due_date: effectiveDueDate,
          due_time: effectiveDueTime,
          ...(tagIds.length > 0 ? { tag_ids: tagIds } : {}),
        },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      setRawInput("");
      setNotes("");
      setShowNotes(false);
      setDueDateOverride(null);
      setDueTimeOverride(null);
      setPriorityOverride(null);
      setListOverride(undefined);
      setMenuOpen(false);
      invalidate();
      inputRef.current?.focus();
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

  function handleToggleDone(task: { id: string; status: TaskStatus }) {
    const markingDone = task.status !== "done";
    if (!markingDone) {
      toggleDone.mutate(task);
      return;
    }
    playTaskCompleteSound();
    setJustDoneIds((prev) => new Set(prev).add(task.id));
    if (statusFilter === "open") {
      setCompletingIds((prev) => new Set(prev).add(task.id));
    }
    window.setTimeout(() => {
      toggleDone.mutate(task);
      window.setTimeout(() => {
        setJustDoneIds((prev) => {
          const next = new Set(prev);
          next.delete(task.id);
          return next;
        });
        setCompletingIds((prev) => {
          const next = new Set(prev);
          next.delete(task.id);
          return next;
        });
      }, 260);
    }, statusFilter === "open" ? 360 : 80);
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!parsed.cleanTitle || createTask.isPending) return;
    createTask.mutate();
  }

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter" && e.shiftKey) {
      e.preventDefault();
      setShowNotes(true);
      requestAnimationFrame(() => notesRef.current?.focus());
    } else if (e.key === "Escape") {
      if (menuOpen) {
        setMenuOpen(false);
      } else if (showNotes && !notes.trim()) {
        setShowNotes(false);
      } else {
        inputRef.current?.blur();
      }
    }
  }

  function applyTagSuggestion(tagName: string) {
    const next = rawInput.replace(/(^|\s)#[\w-]*$/, `$1#${tagName} `);
    setRawInput(next);
    inputRef.current?.focus();
  }

  const showActiveMeta =
    priorityOverride !== null ||
    parsed.priorityIdx !== null ||
    visibility === "private" ||
    Boolean(assigneeId) ||
    parsed.tagNames.length > 0;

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

      <div className={s.composerWrap} ref={composerRef}>
        <form onSubmit={handleSubmit}>
          <div className={s.composerBar}>
            <span className={s.plusIcon} aria-hidden="true">
              <Plus size={16} />
            </span>

            <div className={s.inputFieldWrap}>
              {rawInput && (
                <div ref={highlightRef} className={s.inputHighlightLayer} aria-hidden="true">
                  {parsed.segments.map((seg, idx) => (
                    <span key={idx} className={s.tokenHighlight[seg.kind]}>
                      {seg.text}
                    </span>
                  ))}
                </div>
              )}
              <input
                ref={inputRef}
                className={`${s.composerInput} ${!rawInput ? s.composerInputPlain : ""}`}
                placeholder={`Add task to "${destinationLabel}"`}
                aria-label={`Add task to ${destinationLabel}`}
                value={rawInput}
                onChange={(e) => {
                  setRawInput(e.target.value);
                  requestAnimationFrame(syncScroll);
                }}
                onScroll={syncScroll}
                onKeyUp={syncScroll}
                onSelect={syncScroll}
                onFocus={() => setFocused(true)}
                onBlur={() => setFocused(false)}
                onKeyDown={handleKeyDown}
                disabled={createTask.isPending}
              />
            </div>

            <div className={s.rightSlot}>
              {effectiveDueDate && (
                <button
                  type="button"
                  className={s.inlineChip}
                  onClick={() => setMenuOpen((open) => !open)}
                  title="Change due date"
                >
                  <Calendar size={12} />
                  {formatShortDate(effectiveDueDate)}
                  {effectiveDueTime ? ` ${formatShortTime(effectiveDueTime)}` : ""}
                </button>
              )}
              <button
                type="button"
                className={s.inlineIconPill}
                data-open={menuOpen}
                aria-label="Task options"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
              >
                <ChevronDown size={15} />
              </button>
            </div>
          </div>

          {(focused || rawInput || showNotes || showActiveMeta) && (
            <div className={s.captionRow}>
              <div className={s.activeMetaHints}>
                {visibility === "private" && (
                  <span className={ui.badgeMuted}>
                    <Lock size={10} /> Private
                  </span>
                )}
                {(priorityOverride !== null || parsed.priorityIdx !== null) && (
                  <span className={ui.quadrantBadge[effectivePriority.key]}>
                    {effectivePriority.key}
                  </span>
                )}
                {assigneeId && memberNameById.get(assigneeId) && (
                  <span className={ui.badgeMuted}>
                    {memberNameById.get(assigneeId)}
                  </span>
                )}
                {parsed.tagNames.map((t) => (
                  <span key={t} className={ui.badgeMuted}>
                    #{t}
                  </span>
                ))}
              </div>
              {!showNotes && (
                <button
                  type="button"
                  className={s.notesToggle}
                  onClick={() => {
                    setShowNotes(true);
                    requestAnimationFrame(() => notesRef.current?.focus());
                  }}
                >
                  Shift+↵ Add description
                </button>
              )}
            </div>
          )}

          {showNotes && (
            <textarea
              ref={notesRef}
              className={s.notesArea}
              placeholder="Add description..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                  e.preventDefault();
                  if (parsed.cleanTitle && !createTask.isPending) {
                    createTask.mutate();
                  }
                } else if (e.key === "Escape") {
                  if (!notes.trim()) setShowNotes(false);
                  inputRef.current?.focus();
                }
              }}
            />
          )}
        </form>

        {focused && parsed.activeTagQuery !== null && matchingTags.length > 0 && !menuOpen && (
          <div className={s.tagSuggestMenu} role="listbox" aria-label="Tag suggestions">
            {matchingTags.map((tag) => (
              <button
                key={tag.id}
                type="button"
                className={s.tagSuggestItem}
                onMouseDown={(e) => {
                  e.preventDefault();
                  applyTagSuggestion(tag.name);
                }}
              >
                <Hash size={13} />
                {tag.name}
              </button>
            ))}
          </div>
        )}

        {menuOpen && (
          <div className={s.popover} role="dialog" aria-label="Task options">
            <div className={s.popoverSection}>
              <span className={s.popoverLabel}>Priority</span>
              <div className={s.flagRow}>
                {PRIORITY_OPTIONS.map((opt, idx) => (
                  <button
                    key={opt.key}
                    type="button"
                    className={s.flagBtn[opt.key]}
                    data-active={effectivePriorityIdx === idx}
                    title={opt.label}
                    aria-label={opt.label}
                    onClick={() => setPriorityOverride(idx)}
                  >
                    <Flag size={14} fill={effectivePriorityIdx === idx ? "currentColor" : "none"} />
                  </button>
                ))}
              </div>
            </div>

            <div className={s.popoverSection}>
              <span className={s.popoverLabel}>Due date</span>
              <div className={s.dateQuickRow}>
                {[
                  { label: "Today", iso: addDaysIso(0) },
                  { label: "Tmr", iso: addDaysIso(1) },
                  { label: "+7d", iso: addDaysIso(7) },
                ].map(({ label, iso }) => (
                  <button
                    key={label}
                    type="button"
                    className={s.dateQuickBtn}
                    data-active={effectiveDueDate === iso}
                    onClick={() => setDueDateOverride(effectiveDueDate === iso ? null : iso)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <input
                type="date"
                className={s.popoverSelect}
                value={effectiveDueDate ?? ""}
                onChange={(e) => setDueDateOverride(e.target.value || null)}
                aria-label="Pick due date"
              />
              <input
                type="time"
                className={s.popoverSelect}
                value={effectiveDueTime ?? ""}
                onChange={(e) => setDueTimeOverride(e.target.value || null)}
                aria-label="Pick reminder time"
              />
            </div>

            <div className={s.popoverDivider} />

            <div className={s.popoverSection}>
              <span className={s.popoverLabel}>List</span>
              <select
                className={s.popoverSelect}
                value={effectiveListId ?? ""}
                onChange={(e) => setListOverride(e.target.value || null)}
                aria-label="Destination list"
              >
                {!inboxList && <option value="">Inbox</option>}
                {lists.map((lst) => (
                  <option key={lst.id} value={lst.id}>
                    {lst.name}
                  </option>
                ))}
              </select>
            </div>

            <div className={s.popoverSection}>
              <span className={s.popoverLabel}>Assignee</span>
              <select
                className={s.popoverSelect}
                value={assigneeId}
                onChange={(e) => setAssigneeId(e.target.value)}
                aria-label="Assignee"
              >
                <option value="">Me (default)</option>
                {members.map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
            </div>

            <div className={s.popoverSection}>
              <span className={s.popoverLabel}>Visibility</span>
              <div className={s.visRow}>
                <button
                  type="button"
                  className={s.visBtn}
                  data-active={visibility === "household"}
                  onClick={() => setVisibility("household")}
                >
                  <Users size={12} /> Household
                </button>
                <button
                  type="button"
                  className={s.visBtn}
                  data-active={visibility === "private"}
                  onClick={() => setVisibility("private")}
                >
                  <Lock size={12} /> Private
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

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
              style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}
            >
              {lst.colour && (
                <span
                  aria-hidden="true"
                  style={{
                    width: "7px",
                    height: "7px",
                    borderRadius: "999px",
                    backgroundColor: lst.colour,
                    flexShrink: 0,
                  }}
                />
              )}
              {lst.name}
            </button>
          ))}
          <button
            type="button"
            className={ui.pill}
            onClick={() => setListManagerOpen(true)}
            aria-label="Manage lists"
            style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}
          >
            <SlidersHorizontal size={12} />
            Lists
          </button>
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
            const isJustDone = justDoneIds.has(task.id);
            const isCompleting = completingIds.has(task.id);
            const isDone = task.status === "done" || isJustDone;
            return (
              <div key={task.id} className={s.row} data-completing={isCompleting}>
                <button
                  type="button"
                  className={s.checkBtn}
                  data-done={isDone}
                  data-just-done={isJustDone}
                  aria-label={isDone ? "Reopen task" : "Complete task"}
                  onClick={() => handleToggleDone({ id: task.id, status: task.status })}
                >
                  {isDone && (
                    <span className={s.checkIcon}>
                      <Check size={12} strokeWidth={3} />
                    </span>
                  )}
                </button>
                <div
                  className={s.body}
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
                  <span className={s.taskTitle} data-done={isDone}>
                    {task.title}
                  </span>
                  <div className={s.metaRow}>
                    <span className={ui.quadrantBadge[task.eisenhower_quadrant]}>
                      {task.eisenhower_quadrant}
                    </span>
                    {task.visibility === "private" && (
                      <span className={ui.badgeMuted} title="Private">
                        <Lock size={10} /> Private
                      </span>
                    )}
                    {task.list_id && listById.get(task.list_id) && (
                      <span className={ui.badgeMuted}>
                        {listById.get(task.list_id)?.colour && (
                          <span
                            aria-hidden="true"
                            style={{
                              width: "6px",
                              height: "6px",
                              borderRadius: "999px",
                              backgroundColor: listById.get(task.list_id)?.colour ?? undefined,
                              display: "inline-block",
                              marginRight: "4px",
                            }}
                          />
                        )}
                        {listById.get(task.list_id)?.name}
                      </span>
                    )}
                    {task.assignee_id && memberNameById.get(task.assignee_id) && (
                      <span className={ui.badgeMuted}>
                        {memberNameById.get(task.assignee_id)}
                      </span>
                    )}
                  </div>
                </div>
                {task.due_date && (
                  <span className={s.rightDate}>
                    {formatShortDate(task.due_date)}
                    {task.due_time ? ` · ${formatShortTime(task.due_time)}` : ""}
                  </span>
                )}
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

      {editingTask && (
        <TaskEditorModal task={editingTask} onClose={() => setEditingTask(null)} />
      )}

      {listManagerOpen && (
        <ListManagerModal
          onClose={() => setListManagerOpen(false)}
          onListDeleted={(deletedId) => {
            if (selectedListId === deletedId) setSelectedListId(null);
            if (listOverride === deletedId) setListOverride(undefined);
          }}
        />
      )}
    </div>
  );
}
