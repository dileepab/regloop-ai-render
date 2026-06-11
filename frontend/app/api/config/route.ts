export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({
    apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL || null,
  });
}
