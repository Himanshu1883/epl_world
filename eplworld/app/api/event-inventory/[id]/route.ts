import { django } from "@/lib/django";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(id)) return Response.json({}, { status: 404 });
  const lang = new URL(request.url).searchParams.get("lang") === "ar" ? "ar" : "en";
  try {
    const upstream = await django(`/api/events/${encodeURIComponent(id)}/inventory/?view=display&lang=${lang}`);
    if (!upstream.ok) {
      const payload = await upstream.json().catch(() => ({}));
      return Response.json({ refreshing: Boolean(payload.refreshing) }, { status: upstream.status });
    }
    const { data } = await upstream.json();
    const tickets = (Array.isArray(data.tickets)?data.tickets:[]).filter(Boolean).map((row: Record<string, unknown>) => ({
      id: String(row.ticket_id || ""),
      together: Number(row.maxSeatsTogether || 0),
      color: String(row.block_color || ""),
      notes: Array.isArray(row.ticket_details) ? row.ticket_details.map(x=>String(x?.ticket_name || "")).filter(Boolean) : [],
      category: String(row.seat_category || ""),
      blockId: String(row.block_id || ""),
      categoryId: String(row.category || row.stadium_seat_id || ""),
      section: String(row.full_block_name || ""),
      block: String(row.block_name || row.seat_block_id || ""),
      row: String(row.row || ""),
      type: String(row.ticket_type_name || ""),
      quantity: Number(row.quantity || 0),
      split: Array.isArray(row.split_list) ? row.split_list.map(Number).filter(Number.isFinite) : [],
      label: String(row.price_with_symbol || ""),
      currency: String(row.currency_code || ""),
      amount: Number((row.payable_price as { amount?: number })?.amount ||
        (row.price_brekdown as { total_price?: number })?.total_price || row.price || 0),
    }));
    return Response.json({ tickets }, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ refreshing: true }, { status: 503 });
  }
}
