import Footer from "@/components/Footer";
import Navbar from "@/components/Navbar";
import { usersApi } from "@/lib/api";
import { requireUser } from "@/lib/auth";
import UsersTable from "./UsersTable";

export default async function AdminUsersPage() {
  const user = await requireUser(["admin"]);
  const users = await usersApi.list();

  return (
    <div className="flex min-h-screen flex-col bg-sqe-navy">
      <Navbar user={user} />
      <div className="flex-1 max-w-6xl w-full mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-white">User Management</h1>
          <p className="text-sm text-white/40 mt-1">Add and manage team members</p>
        </div>
        <UsersTable users={users} />
      </div>
      <Footer />
    </div>
  );
}
