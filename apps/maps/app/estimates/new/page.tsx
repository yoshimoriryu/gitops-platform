import Navbar from "@/components/Navbar";
import { multipliersApi, rateCatalogApi } from "@/lib/api";
import { requireUser } from "@/lib/auth";
import CreateEstimateForm from "./CreateEstimateForm";

export default async function NewEstimatePage() {
  const user = await requireUser(["pm"]);
  const [catalog, multipliers] = await Promise.all([
    rateCatalogApi.list(),
    multipliersApi.list(),
  ]);

  return (
    <div className="min-h-screen bg-sqe-navy">
      <Navbar user={user} />
      <CreateEstimateForm catalog={catalog} multipliers={multipliers} />
    </div>
  );
}
