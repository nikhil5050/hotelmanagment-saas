"""Pure billing math. No DB, no framework - easy to unit-test.

Rules (documented in documentation/requirements.md):
* Discount applies to the item subtotal (before tax) and is spread across lines pro-rata;
  the last line absorbs rounding so the parts always add up to the whole.
* Tax-exclusive:  taxable = line - discount_share;  tax = taxable * rate
* Tax-inclusive:  net = line - discount_share;      taxable = net / (1+rate);  tax = net - taxable
* IGST setting => whole tax is IGST; otherwise tax is split into equal CGST + SGST
  (CGST = half rounded, SGST = remainder so CGST+SGST == tax exactly).
* grand_total = sum(taxable) + sum(tax). All amounts rounded half-up to 2 dp per line.
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

TWO = Decimal("0.01")
ZERO = Decimal("0.00")


def q(v: Decimal) -> Decimal:
    return v.quantize(TWO, rounding=ROUND_HALF_UP)


class DiscountError(ValueError):
    pass


@dataclass
class CalcItem:
    name: str
    quantity: int
    unit_price: Decimal
    gst_rate: Decimal  # per-item rate; ignored when GST disabled
    notes: str | None = None


@dataclass
class CalcLine:
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    gst_rate: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    notes: str | None = None

    @property
    def tax(self) -> Decimal:
        return self.cgst + self.sgst + self.igst


@dataclass
class CalcResult:
    lines: list[CalcLine] = field(default_factory=list)
    subtotal: Decimal = ZERO
    discount_amount: Decimal = ZERO
    taxable_amount: Decimal = ZERO
    cgst: Decimal = ZERO
    sgst: Decimal = ZERO
    igst: Decimal = ZERO
    total_tax: Decimal = ZERO
    grand_total: Decimal = ZERO


def calculate(
    items: list[CalcItem],
    *,
    gst_enabled: bool,
    tax_inclusive: bool,
    igst: bool,
    discount_type: str = "none",
    discount_value: Decimal = ZERO,
    max_discount_percent: Decimal = Decimal("100"),
) -> CalcResult:
    res = CalcResult()
    if not items:
        raise DiscountError("Cannot bill an empty order")
    line_totals = [q(i.unit_price * i.quantity) for i in items]
    subtotal = sum(line_totals, ZERO)

    # ---- discount
    discount_value = Decimal(discount_value)
    if discount_type == "percent":
        if discount_value < 0 or discount_value > 100:
            raise DiscountError("Percent discount must be between 0 and 100")
        discount = q(subtotal * discount_value / 100)
    elif discount_type == "amount":
        discount = q(discount_value)
        if discount < 0:
            raise DiscountError("Discount cannot be negative")
    else:
        discount = ZERO
    if discount > subtotal:
        raise DiscountError("Discount cannot exceed the subtotal")
    if subtotal > 0 and discount > q(subtotal * max_discount_percent / 100):
        raise DiscountError(f"Discount exceeds the allowed maximum of {max_discount_percent}%")

    # ---- spread discount
    shares: list[Decimal] = []
    allocated = ZERO
    for idx, lt in enumerate(line_totals):
        if idx == len(items) - 1:
            share = discount - allocated
        else:
            share = q(discount * lt / subtotal) if subtotal else ZERO
            allocated += share
        shares.append(share)

    # ---- per-line tax
    for item, lt, share in zip(items, line_totals, shares):
        net = lt - share
        rate = Decimal(item.gst_rate) if gst_enabled else Decimal("0")
        if rate > 0 and tax_inclusive:
            taxable = q(net / (1 + rate / 100))
            tax = net - taxable
        elif rate > 0:
            taxable = net
            tax = q(taxable * rate / 100)
        else:
            taxable, tax = net, ZERO
        if igst:
            c = s = ZERO
            i_ = tax
        else:
            c = q(tax / 2)
            s = tax - c
            i_ = ZERO
        res.lines.append(CalcLine(item.name, item.quantity, item.unit_price, lt, share, taxable, rate, c, s, i_, item.notes))

    res.subtotal = subtotal
    res.discount_amount = discount
    res.taxable_amount = sum((l.taxable_amount for l in res.lines), ZERO)
    res.cgst = sum((l.cgst for l in res.lines), ZERO)
    res.sgst = sum((l.sgst for l in res.lines), ZERO)
    res.igst = sum((l.igst for l in res.lines), ZERO)
    res.total_tax = res.cgst + res.sgst + res.igst
    res.grand_total = res.taxable_amount + res.total_tax
    return res
