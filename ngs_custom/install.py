# Copyright (c) 2026, NGS and contributors
# For license information, please see license.txt

import json

import frappe

# Roles that production added but which are not defined as fixtures here.
# Creating them idempotently in hooks avoids re-importing Role fixtures
# (which would delete and recreate roles on every migrate).
NGS_ROLES = {
	"Admin Without Submit": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 1,
		"notifications": 1,
		"list_sidebar": 1,
		"bulk_actions": 1,
		"view_switcher": 1,
		"form_sidebar": 1,
		"timeline": 1,
		"dashboard": 1,
	},
	"Administrator Without Submit": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 1,
		"notifications": 1,
		"list_sidebar": 1,
		"bulk_actions": 1,
		"view_switcher": 1,
		"form_sidebar": 1,
		"timeline": 1,
		"dashboard": 1,
	},
	"Claim User": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 1,
		"notifications": 1,
		"list_sidebar": 1,
		"bulk_actions": 1,
		"view_switcher": 1,
		"form_sidebar": 1,
		"timeline": 1,
		"dashboard": 1,
	},
	"Expense claim for Employees": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 1,
		"notifications": 1,
		"list_sidebar": 1,
		"bulk_actions": 1,
		"view_switcher": 1,
		"form_sidebar": 1,
		"timeline": 1,
		"dashboard": 1,
	},
	"Hotel Manager": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 0,
		"notifications": 0,
		"list_sidebar": 0,
		"bulk_actions": 0,
		"view_switcher": 0,
		"form_sidebar": 0,
		"timeline": 0,
		"dashboard": 0,
	},
	"Restaurant Manager": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 0,
		"notifications": 0,
		"list_sidebar": 0,
		"bulk_actions": 0,
		"view_switcher": 0,
		"form_sidebar": 0,
		"timeline": 0,
		"dashboard": 0,
	},
	"Restaurant User": {
		"desk_access": 1,
		"two_factor_auth": 0,
		"search_bar": 0,
		"notifications": 0,
		"list_sidebar": 0,
		"bulk_actions": 0,
		"view_switcher": 0,
		"form_sidebar": 0,
		"timeline": 0,
		"dashboard": 0,
	},
}

# Standard fields that production had added by editing standard DocType JSON files.
# They are recreated as Custom Fields by this app. Remove stale DocField rows on
# sites that were running the modified production apps.
EMBEDDED_STANDARD_FIELDS = {
	"Accounts Settings": ["ignore_is_opening_check_for_reporting"],
	"Company": ["cr_number"],
	"Customer": ["cr_number"],
	"Sales Invoice": ["project_name", "contract", "period", "amount_in_words_arabic"],
	"Sales Order": ["project_name", "contract", "period", "amount_in_words_arabic"],
}

REPORT_SETTINGS = {
	"General Ledger": {"module": "NGS Custom", "add_total_row": 1},
	"Detailed Asset Depreciations and Balances Enabled": {"module": "NGS Custom", "add_total_row": 0},
	"Asset Depreciations and Balances": {"add_total_row": 0},
	"Fixed Asset Register": {"add_total_row": 0},
}

HOME_ONBOARDING_BLOCK_ID = "aCk49ShVRs"


def ensure_roles():
	for role_name, properties in NGS_ROLES.items():
		if frappe.db.exists("Role", role_name):
			continue
		doc = frappe.get_doc({
			"doctype": "Role",
			"role_name": role_name,
			"disabled": 0,
			"is_custom": 0,
			**properties,
		})
		doc.flags.ignore_permissions = True
		doc.insert(ignore_permissions=True)


def remove_embedded_standard_fields():
	for doctype, fieldnames in EMBEDDED_STANDARD_FIELDS.items():
		changed = False
		for fieldname in fieldnames:
			if frappe.db.exists("DocField", {"parent": doctype, "fieldname": fieldname}):
				frappe.db.delete("DocField", {"parent": doctype, "fieldname": fieldname})
				changed = True
		if changed:
			frappe.clear_cache(doctype=doctype)


def deduplicate_standard_fields():
	# ERPNext v14.74.0 ships Loan Refund / Loan Balance Adjustment with two
	# identical 'amended_from' DocField rows. validate_fields_for_doctype() fails
	# on them whenever a custom JSON file is synced for those doctypes.
	for doctype in ("Loan Balance Adjustment", "Loan Refund"):
		rows = frappe.db.sql(
			"select name, fieldname from `tabDocField` where parent=%s order by idx, name",
			doctype,
			as_dict=True,
		)
		seen = set()
		changed = False
		for row in rows:
			if row.fieldname in seen:
				frappe.db.delete("DocField", {"name": row.name})
				changed = True
			else:
				seen.add(row.fieldname)
		if changed:
			frappe.clear_cache(doctype=doctype)


def apply_workspace_customizations():
	if frappe.db.exists("Workspace", "Home"):
		content = frappe.db.get_value("Workspace", "Home", "content")
		try:
			blocks = json.loads(content) if content else []
		except Exception:
			blocks = None
		if isinstance(blocks, list):
			filtered = [
				block for block in blocks
				if not (
					isinstance(block, dict)
					and (
						block.get("id") == HOME_ONBOARDING_BLOCK_ID
						or block.get("type") == "onboarding"
					)
				)
			]
			if len(filtered) != len(blocks):
				frappe.db.set_value(
					"Workspace", "Home", "content",
					json.dumps(filtered, separators=(",", ":")),
					update_modified=False,
				)
				frappe.clear_document_cache("Workspace", "Home")
				frappe.clear_cache(doctype="Workspace")

	if frappe.db.exists("Workspace", "Integrations"):
		if frappe.db.get_value("Workspace", "Integrations", "public") != 0:
			frappe.db.set_value("Workspace", "Integrations", "public", 0, update_modified=False)
			frappe.clear_document_cache("Workspace", "Integrations")
			frappe.clear_cache(doctype="Workspace")


def apply_report_settings():
	for report_name, settings in REPORT_SETTINGS.items():
		if not frappe.db.exists("Report", report_name):
			continue
		changed = False
		for field, value in settings.items():
			if frappe.db.get_value("Report", report_name, field) != value:
				frappe.db.set_value("Report", report_name, field, value, update_modified=False)
				changed = True
		if changed:
			frappe.clear_document_cache("Report", report_name)
			frappe.clear_cache(doctype="Report")


def apply_letter_head_settings():
	# Production's NGS Head letter is not marked as default and no global
	# letter_head default exists. Importing the fixture on a site without any
	# letter head makes Frappe auto-select it as default, so restore the
	# production state when the default points at our own fixture.
	letter_head_name = "NGS Head letter"
	if not frappe.db.exists("Letter Head", letter_head_name):
		return
	if frappe.db.get_value("DefaultValue", {"defkey": "letter_head", "defvalue": letter_head_name, "parent": "__default"}):
		frappe.defaults.clear_default("letter_head", letter_head_name, "__default")
	if frappe.db.exists("DefaultValue", {"defkey": "default_letter_head_content", "parent": "__default"}):
		try:
			content = frappe.db.get_value("Letter Head", letter_head_name, "content") or ""
			default_content = frappe.db.get_value("DefaultValue", {"defkey": "default_letter_head_content", "parent": "__default"}, "defvalue")
			if default_content == content or "ngs_head_letter.png" in (default_content or ""):
				frappe.defaults.clear_default("default_letter_head_content", parent="__default")
		except Exception:
			pass
	if frappe.db.get_value("Letter Head", letter_head_name, "is_default"):
		frappe.db.set_value("Letter Head", letter_head_name, "is_default", 0, update_modified=False)
		frappe.clear_document_cache("Letter Head", letter_head_name)
		frappe.clear_cache(doctype="Letter Head")


def apply_skipped_custom_perms():
	# Custom JSON files are skipped for Payment Gateway Account (invalid standard
	# Link to the removed Payment Gateway DocType). Apply its custom permissions
	# directly here, mirroring sync_customizations_for_doctype().
	data_path = frappe.get_app_path("ngs_custom", "data", "skipped_custom_perms.json")
	with open(data_path, encoding="utf-8") as f:
		data = json.load(f)
	for doctype, rows in data.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		frappe.db.delete("Custom DocPerm", {"parent": doctype})
		for row in rows:
			doc = dict(row)
			doc["doctype"] = "Custom DocPerm"
			frappe.get_doc(doc).db_insert()
		frappe.clear_cache(doctype=doctype)


def apply_customizations():
	apply_workspace_customizations()
	apply_report_settings()
	apply_letter_head_settings()
	apply_skipped_custom_perms()


def before_install():
	ensure_roles()
	remove_embedded_standard_fields()
	deduplicate_standard_fields()


def after_install():
	ensure_roles()
	apply_customizations()


def before_migrate():
	ensure_roles()
	remove_embedded_standard_fields()
	deduplicate_standard_fields()


def after_migrate():
	ensure_roles()
	apply_customizations()


def after_sync():
	ensure_roles()
	apply_customizations()
