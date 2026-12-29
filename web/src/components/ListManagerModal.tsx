import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lock, Pencil, Plus, Trash2, Users, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { api, type Visibility } from "../api/client";
import type { components } from "../api/schema";
import * as s from "./ListManagerModal.css";
import * as m from "./TaskEditorModal.css";
import * as ui from "./ui.css";

type ListItem = components["schemas"]["ListResponse"];

const LIST_COLOURS = [
  "#d45a3d",
  "#e07a24",
  "#c49328",
  "#3b8b5b",
  "#2f7d99",
  "#4c69c9",
  "#8456b8",
  "#b84f7f",
];

function isInboxList(name: string): boolean {
  return name.trim().toLowerCase() === "inbox";
}

function getApiErrorMessage(error: unknown, fallback: string): string {
  if (error && typeof error === "object" && "detail" in error) {
    const detail = (error as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) return detail;
  }
  return fallback;
}

interface ListManagerModalProps {
  onClose: () => void;
  onListDeleted?: (deletedId: string) => void;
}

export function ListManagerModal({ onClose, onListDeleted }: ListManagerModalProps) {
  const qc = useQueryClient();
  const [newName, setNewName] = useState("");
  const [newColour, setNewColour] = useState<string | null>(LIST_COLOURS[0]);
  const [newVisibility, setNewVisibility] = useState<Visibility>("household");
  const [createError, setCreateError] = useState<string | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editColour, setEditColour] = useState<string | null>(null);
  const [editVisibility, setEditVisibility] = useState<Visibility>("household");
  const [editError, setEditError] = useState<string | null>(null);

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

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

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["lists"] });
    void qc.invalidateQueries({ queryKey: ["tasks"] });
  };

  const createList = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/lists", {
        body: {
          name: newName.trim(),
          colour: newColour,
          visibility: newVisibility,
        },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      setNewName("");
      setCreateError(null);
      invalidate();
    },
    onError: (err) => {
      setCreateError(getApiErrorMessage(err, "Could not create list."));
    },
  });

  const updateList = useMutation({
    mutationFn: async (item: ListItem) => {
      const body: {
        name?: string;
        colour: string | null;
        visibility: Visibility;
      } = {
        colour: editColour,
        visibility: editVisibility,
      };
      if (!isInboxList(item.name)) {
        body.name = editName.trim();
      }
      const { data, error } = await api.PATCH("/lists/{list_id}", {
        params: { path: { list_id: item.id } },
        body,
      });
      if (error) throw error;
      return data;
    },
    onSuccess: () => {
      setEditingId(null);
      setEditError(null);
      invalidate();
    },
    onError: (err) => {
      setEditError(getApiErrorMessage(err, "Could not update list."));
    },
  });

  const deleteList = useMutation({
    mutationFn: async (listId: string) => {
      const { error } = await api.DELETE("/lists/{list_id}", {
        params: { path: { list_id: listId } },
      });
      if (error) throw error;
      return listId;
    },
    onSuccess: (deletedId) => {
      setConfirmDeleteId(null);
      onListDeleted?.(deletedId);
      invalidate();
    },
  });

  function startEdit(item: ListItem) {
    setConfirmDeleteId(null);
    setEditError(null);
    setEditingId(item.id);
    setEditName(item.name);
    setEditColour(item.colour);
    setEditVisibility(item.visibility);
  }

  function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!newName.trim() || createList.isPending) return;
    setCreateError(null);
    createList.mutate();
  }

  const lists = listsQuery.data ?? [];

  return (
    <div
      className={m.backdrop}
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={m.sheet}
        role="dialog"
        aria-modal="true"
        aria-label="Manage lists"
      >
        <div className={m.header}>
          <h2 className={m.heading}>Manage lists</h2>
          <button type="button" className={m.closeBtn} onClick={onClose} aria-label="Close">
            <X size={17} />
          </button>
        </div>

        <form className={s.addForm} onSubmit={handleCreate}>
          <span className={m.label}>New list</span>
          <div style={{ display: "flex", gap: "8px" }}>
            <input
              className={m.input}
              placeholder="List name (e.g. Errands, Work)"
              value={newName}
              onChange={(e) => {
                setNewName(e.target.value);
                if (createError) setCreateError(null);
              }}
              aria-label="New list name"
            />
            <button
              type="submit"
              className={ui.primaryBtn}
              disabled={!newName.trim() || createList.isPending}
              style={{ flexShrink: 0, display: "inline-flex", alignItems: "center", gap: "4px" }}
            >
              <Plus size={14} /> Add
            </button>
          </div>

          <div className={s.inlineControls}>
            <div className={s.colourRow} role="radiogroup" aria-label="List colour">
              <button
                type="button"
                className={s.swatchNone}
                data-active={newColour === null}
                title="No colour"
                aria-label="No colour"
                onClick={() => setNewColour(null)}
              />
              {LIST_COLOURS.map((hex) => (
                <button
                  key={hex}
                  type="button"
                  className={s.swatchBtn}
                  data-active={newColour === hex}
                  style={{ backgroundColor: hex }}
                  title={hex}
                  aria-label={`Colour ${hex}`}
                  onClick={() => setNewColour(hex)}
                />
              ))}
            </div>

            <div className={m.visRow}>
              <button
                type="button"
                className={m.visBtn}
                data-active={newVisibility === "household"}
                onClick={() => setNewVisibility("household")}
              >
                <Users size={12} /> Household
              </button>
              <button
                type="button"
                className={m.visBtn}
                data-active={newVisibility === "private"}
                onClick={() => setNewVisibility("private")}
              >
                <Lock size={12} /> Private
              </button>
            </div>
          </div>

          {createError && <p className={s.errorText}>{createError}</p>}
        </form>

        <div className={s.divider} />

        <div className={s.listStack}>
          <span className={m.label}>Your lists</span>
          {lists.length === 0 ? (
            <p className={s.hint}>
              No custom lists yet. New tasks go to <strong>Inbox</strong> by default.
            </p>
          ) : (
            lists.map((item) => {
              const isInbox = isInboxList(item.name);
              if (editingId === item.id) {
                return (
                  <div key={item.id} className={s.editRow}>
                    <input
                      className={m.input}
                      value={editName}
                      onChange={(e) => {
                        setEditName(e.target.value);
                        if (editError) setEditError(null);
                      }}
                      disabled={isInbox}
                      aria-label="Edit list name"
                    />
                    <div className={s.inlineControls}>
                      <div className={s.colourRow}>
                        <button
                          type="button"
                          className={s.swatchNone}
                          data-active={editColour === null}
                          title="No colour"
                          aria-label="No colour"
                          onClick={() => setEditColour(null)}
                        />
                        {LIST_COLOURS.map((hex) => (
                          <button
                            key={hex}
                            type="button"
                            className={s.swatchBtn}
                            data-active={editColour === hex}
                            style={{ backgroundColor: hex }}
                            aria-label={`Colour ${hex}`}
                            onClick={() => setEditColour(hex)}
                          />
                        ))}
                      </div>
                      <div className={m.visRow}>
                        <button
                          type="button"
                          className={m.visBtn}
                          data-active={editVisibility === "household"}
                          onClick={() => setEditVisibility("household")}
                        >
                          <Users size={12} /> Household
                        </button>
                        <button
                          type="button"
                          className={m.visBtn}
                          data-active={editVisibility === "private"}
                          onClick={() => setEditVisibility("private")}
                        >
                          <Lock size={12} /> Private
                        </button>
                      </div>
                    </div>
                    {editError && <p className={s.errorText}>{editError}</p>}
                    <div style={{ display: "flex", justifyContent: "flex-end", gap: "6px" }}>
                      <button
                        type="button"
                        className={ui.ghostBtn}
                        onClick={() => {
                          setEditingId(null);
                          setEditError(null);
                        }}
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        className={ui.primaryBtn}
                        disabled={(!isInbox && !editName.trim()) || updateList.isPending}
                        onClick={() => updateList.mutate(item)}
                        style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}
                      >
                        <Check size={14} /> Save
                      </button>
                    </div>
                  </div>
                );
              }

              return (
                <div key={item.id} className={s.listRow}>
                  <span
                    className={s.dot}
                    style={item.colour ? { backgroundColor: item.colour } : undefined}
                  />
                  <span className={s.rowName}>{item.name}</span>
                  {isInbox && <span className={ui.badgeMuted}>Default</span>}
                  {item.visibility === "private" && (
                    <span className={ui.badgeMuted} title="Private">
                      <Lock size={10} /> Private
                    </span>
                  )}
                  {confirmDeleteId === item.id ? (
                    <div className={s.confirmWrap}>
                      <span>Delete?</span>
                      <button
                        type="button"
                        className={s.confirmYesBtn}
                        disabled={deleteList.isPending}
                        onClick={() => deleteList.mutate(item.id)}
                      >
                        Yes
                      </button>
                      <button
                        type="button"
                        className={s.confirmNoBtn}
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        No
                      </button>
                    </div>
                  ) : (
                    <div className={s.rowActions}>
                      <button
                        type="button"
                        className={s.iconBtn}
                        aria-label={`Edit ${item.name}`}
                        onClick={() => startEdit(item)}
                      >
                        <Pencil size={14} />
                      </button>
                      <button
                        type="button"
                        className={s.iconBtnDanger}
                        aria-label={`Delete ${item.name}`}
                        title={isInbox ? "Inbox cannot be deleted" : `Delete ${item.name}`}
                        disabled={isInbox}
                        onClick={() => setConfirmDeleteId(item.id)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        <p className={s.hint}>
          Deleting a list keeps its tasks and moves them back to <strong>Inbox</strong>.
        </p>
      </div>
    </div>
  );
}
