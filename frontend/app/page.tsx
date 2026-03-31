import { ScreenerDashboard } from "@/components/screener/screener-dashboard";
import { getScreenerData } from "@/lib/data";

export const dynamic = "force-static";

export default async function Home() {
  const data = await getScreenerData();

  return <ScreenerDashboard data={data} />;
}
