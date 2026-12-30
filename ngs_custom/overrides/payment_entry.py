# Copyright (c) 2026, NGS and contributors
# For license information, please see license.txt

from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry


class CustomPaymentEntry(PaymentEntry):
	def validate_allocated_amount(self):
		# Production customization: allocation validation is disabled.
		return
