"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState, useTransition } from "react";
import { formatDate, type Role, type User } from "@/lib/types";
import { addUserAction, deleteUserAction, updateRoleAction } from "./actions";

const ROLES: Role[] = ["admin", "pm", "approver"];

const ROLE_STYLE: Record<Role, string> = {
  admin: "bg-sqe-purple/10 text-sqe-purple border border-sqe-purple/20",
  pm: "bg-sqe-blue/10 text-sqe-blue border border-sqe-blue/20",
  approver: "bg-yellow-500/10 text-yellow-300 border border-yellow-500/20",
};

export default function UsersTable({ users }: { users: User[] }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [addEmail, setAddEmail] = useState("");
  const [addName, setAddName] = useState("");
  const [addRole, setAddRole] = useState<Role>("pm");
  const [addError, setAddError] = useState<string | null>(null);
  const [tableError, setTableError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editRole, setEditRole] = useState<Role>("pm");

  function handleAdd(e: FormEvent) {
    e.preventDefault();
    setAddError(null);
    startTransition(async () => {
      const res = await addUserAction(addEmail, addName, addRole);
      if (res.error) {
        setAddError(res.error);
        return;
      }
      setAddEmail("");
      setAddName("");
      setAddRole("pm");
      router.refresh();
    });
  }

  function handleDelete(id: number) {
    if (!confirm("Delete this user?")) return;
    setTableError(null);
    startTransition(async () => {
      const res = await deleteUserAction(id);
      if (res.error) setTableError(res.error);
      else router.refresh();
    });
  }

  function handleEditSave(id: number) {
    setTableError(null);
    startTransition(async () => {
      const res = await updateRoleAction(id, editRole);
      if (res.error) {
        setTableError(res.error);
        return;
      }
      setEditingId(null);
      router.refresh();
    });
  }

  return (
    <>
      <form onSubmit={handleAdd} className="card p-4 sm:p-6 mb-8">
        <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-4">
          Add User
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_140px_120px] gap-3">
          <input
            className="input"
            placeholder="Email"
            type="email"
            value={addEmail}
            onChange={(e) => setAddEmail(e.target.value)}
            required
          />
          <input
            className="input"
            placeholder="Full name"
            value={addName}
            onChange={(e) => setAddName(e.target.value)}
            required
          />
          <select
            className="input"
            value={addRole}
            onChange={(e) => setAddRole(e.target.value as Role)}
          >
            {ROLES.map((r) => (
              <option key={r} value={r} className="bg-sqe-navy">
                {r}
              </option>
            ))}
          </select>
          <button type="submit" disabled={pending} className="btn-primary">
            {pending ? "Working…" : "Add User"}
          </button>
        </div>
        {addError && <p className="mt-2 text-sm text-red-400">{addError}</p>}
      </form>

      {tableError && <p className="text-red-400 text-sm mb-4">{tableError}</p>}

      <div className="card overflow-x-auto">
        <table className="w-full text-sm min-w-[640px]">
          <thead>
            <tr className="border-b border-sqe-border text-white/30 text-xs uppercase tracking-wide">
              <th className="px-5 py-3 text-left font-medium">Email</th>
              <th className="px-5 py-3 text-left font-medium">Name</th>
              <th className="px-5 py-3 text-left font-medium">Role</th>
              <th className="px-5 py-3 text-left font-medium">Added</th>
              <th className="px-5 py-3" />
            </tr>
          </thead>
          <tbody>
            {users.map((u, i) => (
              <tr
                key={u.id}
                className={`hover:bg-white/3 transition-colors ${
                  i < users.length - 1 ? "border-b border-sqe-border" : ""
                }`}
              >
                <td className="px-5 py-4 text-white/70">{u.email}</td>
                <td className="px-5 py-4 text-white/50">{u.name ?? "—"}</td>
                <td className="px-5 py-4">
                  {editingId === u.id ? (
                    <div className="flex items-center gap-2">
                      <select
                        value={editRole}
                        onChange={(e) => setEditRole(e.target.value as Role)}
                        className="input py-1 text-xs"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r} className="bg-sqe-navy">
                            {r}
                          </option>
                        ))}
                      </select>
                      <button
                        onClick={() => handleEditSave(u.id)}
                        disabled={pending}
                        className="text-xs text-sqe-blue hover:underline"
                      >
                        Save
                      </button>
                      <button
                        onClick={() => setEditingId(null)}
                        className="text-xs text-white/30 hover:underline"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : u.is_bootstrap_admin ? (
                    <span
                      title="Default admin (configured via BOOTSTRAP_ADMIN_EMAIL) — role is locked"
                      className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium ${ROLE_STYLE[u.role]}`}
                    >
                      {u.role}
                    </span>
                  ) : (
                    <button
                      onClick={() => {
                        setEditingId(u.id);
                        setEditRole(u.role);
                      }}
                      className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium cursor-pointer hover:opacity-80 transition-opacity ${ROLE_STYLE[u.role]}`}
                    >
                      {u.role}
                    </button>
                  )}
                </td>
                <td className="px-5 py-4 text-white/30 text-xs">{formatDate(u.created_at)}</td>
                <td className="px-5 py-4 text-right">
                  {u.is_bootstrap_admin ? (
                    <span
                      className="text-xs text-white/20"
                      title="Default admin cannot be removed"
                    >
                      Default admin
                    </span>
                  ) : (
                    <button
                      onClick={() => handleDelete(u.id)}
                      disabled={pending}
                      className="text-xs text-white/20 hover:text-red-400 transition-colors disabled:opacity-50"
                    >
                      Remove
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
