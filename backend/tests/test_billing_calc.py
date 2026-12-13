from decimal import Decimal as D

import pytest

from app.services.billing_calc import CalcItem, DiscountError, calculate


def calc(items, **kw):
    d = dict(gst_enabled=True, tax_inclusive=False, igst=False)
    d.update(kw)
    return calculate(items, **d)


def test_exclusive_gst_cgst_sgst():
    r = calc([CalcItem("a", 2, D("100"), D("5"))])
    assert (r.subtotal, r.taxable_amount, r.total_tax, r.cgst, r.sgst, r.igst, r.grand_total) == (D("200"), D("200"), D("10"), D("5"), D("5"), D("0"), D("210"))


def test_inclusive_gst():
    r = calc([CalcItem("a", 3, D("105"), D("5"))], tax_inclusive=True)
    assert (r.taxable_amount, r.total_tax, r.grand_total) == (D("300.00"), D("15.00"), D("315.00"))


def test_igst():
    r = calc([CalcItem("a", 1, D("100"), D("18"))], igst=True)
    assert (r.cgst, r.sgst, r.igst, r.grand_total) == (D("0"), D("0"), D("18.00"), D("118.00"))


def test_gst_disabled_ignores_rates():
    r = calc([CalcItem("a", 1, D("100"), D("18"))], gst_enabled=False)
    assert r.total_tax == 0 and r.grand_total == D("100.00")


def test_percent_discount_then_tax():
    r = calc([CalcItem("a", 1, D("200"), D("5"))], discount_type="percent", discount_value=D("10"))
    assert (r.discount_amount, r.taxable_amount, r.total_tax, r.grand_total) == (D("20.00"), D("180.00"), D("9.00"), D("189.00"))


def test_flat_discount_spread_sums_exactly():
    items = [CalcItem("a", 1, D("33.33"), D("5")), CalcItem("b", 1, D("33.33"), D("12")), CalcItem("c", 1, D("33.34"), D("18"))]
    r = calc(items, discount_type="amount", discount_value=D("10"))
    assert sum(l.discount_amount for l in r.lines) == D("10.00")
    assert r.grand_total == r.taxable_amount + r.total_tax
    assert r.cgst + r.sgst == r.total_tax


def test_odd_tax_split_adds_up():
    r = calc([CalcItem("a", 1, D("0.50"), D("5"))])  # tax 0.025 -> 0.03 -> cgst .02 sgst .01
    assert r.cgst + r.sgst == r.total_tax


def test_discount_limits():
    with pytest.raises(DiscountError):
        calc([CalcItem("a", 1, D("100"), D("5"))], discount_type="amount", discount_value=D("100.01"))
    with pytest.raises(DiscountError):
        calc([CalcItem("a", 1, D("100"), D("5"))], discount_type="percent", discount_value=D("101"))
    with pytest.raises(DiscountError):
        calc([CalcItem("a", 1, D("100"), D("5"))], discount_type="percent", discount_value=D("30"), max_discount_percent=D("20"))
    with pytest.raises(DiscountError):
        calc([CalcItem("a", 1, D("100"), D("5"))], discount_type="amount", discount_value=D("-1"))
    with pytest.raises(DiscountError):
        calc([])


def test_full_discount_gives_zero_total():
    r = calc([CalcItem("a", 1, D("100"), D("5"))], discount_type="percent", discount_value=D("100"))
    assert r.grand_total == 0
