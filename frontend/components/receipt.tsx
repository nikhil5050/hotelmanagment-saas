import { fmtDateTime, money } from "@/lib/utils";
import type { Bill } from "@/types";

// Monochrome 80mm receipt. Everything shown comes from the stored bill snapshot.
export default function Receipt({ bill }: { bill: Bill }) {
  const r = bill.restaurant_snapshot; const c = bill.currency;
  const m = (v: string) => money(v, c);
  return (
    <div className="receipt" data-testid="receipt">
      <div className="center">
        {r.logo_url && <img src={r.logo_url} alt="" style={{ maxWidth: "40mm", maxHeight: "18mm", margin: "0 auto 4px", filter: "grayscale(1)" }} />}
        <div className="bold" style={{ fontSize: 15 }}>{r.name}</div>
        {r.address && <div>{r.address}</div>}
        {r.contact_number && <div>Tel: {r.contact_number}</div>}
        {r.gstin && <div>GSTIN: {r.gstin}</div>}
      </div>
      <hr />
      <div className="row"><span>Bill #{bill.bill_number}</span><span>Order #{bill.order_number}</span></div>
      <div className="row"><span>Table: {bill.table_number}</span><span>{fmtDateTime(bill.created_at, bill.timezone)}</span></div>
      {bill.status === "voided" && <div className="center bold" style={{ border: "1px solid #000", margin: "4px 0", padding: 2 }}>*** VOID ***</div>}
      <hr />
      <div className="row bold"><span style={{ flex: 1 }}>Item</span><span style={{ width: 28, textAlign: "right" }}>Qty</span><span style={{ width: 56, textAlign: "right" }}>Rate</span><span style={{ width: 62, textAlign: "right" }}>Amt</span></div>
      {bill.items.map((i, n) => (
        <div key={n} style={{ marginTop: 2 }}>
          <div className="row"><span style={{ flex: 1, wordBreak: "break-word" }}>{i.product_name}</span><span style={{ width: 28, textAlign: "right" }}>{i.quantity}</span><span style={{ width: 56, textAlign: "right" }}>{Number(i.unit_price).toFixed(2)}</span><span style={{ width: 62, textAlign: "right" }}>{Number(i.line_total).toFixed(2)}</span></div>
          {i.notes && <div style={{ fontSize: 10 }}>  ({i.notes})</div>}
        </div>))}
      <hr />
      <div className="row"><span>Subtotal</span><span>{m(bill.subtotal)}</span></div>
      {Number(bill.discount_amount) > 0 && <div className="row"><span>Discount{bill.discount_type === "percent" ? ` (${Number(bill.discount_value)}%)` : ""}</span><span>-{m(bill.discount_amount)}</span></div>}
      {bill.gst_enabled && <>
        <div className="row"><span>Taxable amount</span><span>{m(bill.taxable_amount)}</span></div>
        {Number(bill.igst) > 0 ? <div className="row"><span>IGST</span><span>{m(bill.igst)}</span></div> : <><div className="row"><span>CGST</span><span>{m(bill.cgst)}</span></div><div className="row"><span>SGST</span><span>{m(bill.sgst)}</span></div></>}
      </>}
      <hr />
      <div className="row bold" style={{ fontSize: 15 }}><span>GRAND TOTAL</span><span>{m(bill.grand_total)}</span></div>
      {bill.payments?.length > 1
        ? <>{bill.payments.map((p) => <div className="row" key={p.method}><span style={{ textTransform: "uppercase" }}>Paid by {p.method}</span><span>{m(p.amount)}</span></div>)}</>
        : <div className="row"><span>Paid by</span><span style={{ textTransform: "uppercase" }}>{bill.payment_method}</span></div>}
      {bill.gst_enabled && bill.tax_inclusive && <div style={{ fontSize: 10 }}>Prices inclusive of GST</div>}
      <hr />
      <div className="center">{r.footer || "Thank you! Visit again."}</div>
    </div>
  );
}
