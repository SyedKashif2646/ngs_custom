# Copyright (c) 2026, NGS and contributors
# For license information, please see license.txt

try:
	import frappe

	if getattr(frappe.local, "site", None):
		from ngs_custom.ksa_patch import apply_ksa_tax_patch

		apply_ksa_tax_patch()
except Exception:
	# KSA Compliance may not be available in every tooling context.
	pass
__version__ = "0.0.1"
