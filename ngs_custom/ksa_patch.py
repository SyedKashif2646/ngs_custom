# Copyright (c) 2026, NGS and contributors
# For license information, please see license.txt

from decimal import Decimal, ROUND_HALF_UP

import frappe


def _get_amounts(tax_category):
	"""NGS customized tax amount calculation (from production KSA Compliance)."""
	taxable_amount = 0
	tax_amount = 0
	total_discount = 0
	amounts = frappe._dict()
	for row in tax_category.items:
		taxable_amount += row.net_amount
		tax_amount += row.tax_amount
		total_discount += row.amount - row.net_amount

	# Standard-rate VAT is calculated on the category taxable amount.
	# Summing already-rounded line VAT can differ by a halalah (NGS-INV-000858).
	if tax_category.tax_category.zatca_tax_category_id.tax_category_code == "S":
		category_base = sum((Decimal(str(row.net_amount)) for row in tax_category.items), Decimal("0"))
		category_base = category_base.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		category_vat = category_base * Decimal(str(tax_category.tax_category.percent)) / Decimal("100")
		tax_amount = float(category_vat.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

	amounts.taxable_amount = taxable_amount
	amounts.tax_amount = tax_amount
	amounts.total_discount = total_discount

	return amounts


def apply_ksa_tax_patch():
	"""Monkeypatch KSA Compliance tax rounding with the production customization."""
	from ksa_compliance.output_models import tax as ksa_tax

	if getattr(ksa_tax, "_ngs_custom_patched", False):
		return
	ksa_tax._get_amounts = _get_amounts
	ksa_tax._ngs_custom_patched = True
