import { SocialDashboard } from "@/components/social/social-dashboard"
import { getSocialData } from "@/lib/social-data"

export const dynamic = "force-static"

export default async function SocialPage() {
  const data = await getSocialData()

  return <SocialDashboard data={data} />
}
