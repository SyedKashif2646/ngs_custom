# Copyright (c) 2013, Frappe Technologies Pvt. Ltd.
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, flt, formatdate

def execute(filters=None):
    if not filters:
        filters = {}
        
    # Ensure required filter fields exist and have correct values
    if not filters.get('from_date') or not filters.get('to_date') or not filters.get('company'):
        frappe.throw(_("Please set From Date, To Date, and Company filters."))

    filters.day_before_from_date = add_days(filters.from_date, -1)
    
    # Get columns and data
    columns, data = get_columns(filters), get_data(filters)
    
    return columns, data

def get_data(filters):
    data = []

    # Fetch asset categories and assets data
    asset_categories = get_asset_categories(filters)
    # frappe.msgprint(frappe.as_json(asset_categories))
    assets = get_assets(filters)

    if not asset_categories:
        frappe.msgprint(_("No asset categories found for the given filters."))
    
    # Loop through asset categories and compute necessary values
    for asset_category in asset_categories:
        row = frappe._dict()

        row.update(asset_category)
        
        row.cost_as_on_to_date = (
            flt(row.cost_as_on_from_date)
            + flt(row.cost_of_new_purchase)
            - flt(row.cost_of_sold_asset)
            - flt(row.cost_of_scrapped_asset)
        )
        
        # Find matching asset data for the current asset category
        asset_data = next(
    (asset for asset in assets if asset.get("asset_name", "") == asset_category.get("asset_name", "")),
    None
)

        if asset_data:
            row.update(asset_data)

            row.accumulated_depreciation_as_on_to_date = (
                flt(row.accumulated_depreciation_as_on_from_date)
                + flt(row.depreciation_amount_during_the_period)
                - flt(row.depreciation_eliminated_during_the_period)
            )

            row.net_asset_value_as_on_from_date = (
                flt(row.cost_as_on_from_date) - flt(row.accumulated_depreciation_as_on_from_date)
            )

            row.net_asset_value_as_on_to_date = (
                flt(row.cost_as_on_to_date) - flt(row.accumulated_depreciation_as_on_to_date)
            )

            data.append(row)
    
    return data

def get_asset_categories(filters):
    condition = ""
    if filters.get("asset_category"):
        condition += " and asset_category = %(asset_category)s"
    
    return frappe.db.sql(
        f"""
        SELECT asset_name,
               ifnull(sum(
                    case when purchase_date < %(from_date)s 
                         and (ifnull(disposal_date, 0) = 0 or disposal_date >= %(from_date)s)
                         then gross_purchase_amount
                    else 0 end), 0) as cost_as_on_from_date,
               ifnull(sum(
                    case when purchase_date >= %(from_date)s then gross_purchase_amount
                    else 0 end), 0) as cost_of_new_purchase,
               ifnull(sum(
                    case when ifnull(disposal_date, 0) != 0 and disposal_date >= %(from_date)s and disposal_date <= %(to_date)s
                    and status = "Sold" then gross_purchase_amount
                    else 0 end), 0) as cost_of_sold_asset,
               ifnull(sum(
                    case when ifnull(disposal_date, 0) != 0 and disposal_date >= %(from_date)s and disposal_date <= %(to_date)s
                    and status = "Scrapped" then gross_purchase_amount
                    else 0 end), 0) as cost_of_scrapped_asset
        FROM `tabAsset`
        WHERE docstatus=1 and company=%(company)s and purchase_date <= %(to_date)s {condition}
        GROUP BY asset_name
        """,
        {
            "to_date": filters.to_date,
            "from_date": filters.from_date,
            "company": filters.company,
            "asset_category": filters.get("asset_category")
        },
        as_dict=1,
    )

def get_assets(filters):
    condition = ""
    if filters.get("asset_category"):
        condition = " and a.asset_category = '{}'".format(filters.get("asset_category"))

    return frappe.db.sql(
        """
        SELECT results.asset_name,
               sum(results.accumulated_depreciation_as_on_from_date) as accumulated_depreciation_as_on_from_date,
               sum(results.depreciation_eliminated_during_the_period) as depreciation_eliminated_during_the_period,
               sum(results.depreciation_amount_during_the_period) as depreciation_amount_during_the_period
        FROM (
            SELECT a.asset_name,  
                   ifnull(sum(
                        case when gle.posting_date < %(from_date)s 
                             and (ifnull(a.disposal_date, 0) = 0 or a.disposal_date >= %(from_date)s)
                             then gle.debit
                        else 0 end), 0) as accumulated_depreciation_as_on_from_date,
                   ifnull(sum(
                        case when ifnull(a.disposal_date, 0) != 0 and a.disposal_date >= %(from_date)s
                             and a.disposal_date <= %(to_date)s and gle.posting_date <= a.disposal_date
                             then gle.debit
                        else 0 end), 0) as depreciation_eliminated_during_the_period,
                   ifnull(sum(
                        case when gle.posting_date >= %(from_date)s and gle.posting_date <= %(to_date)s
                             and (ifnull(a.disposal_date, 0) = 0 or gle.posting_date <= a.disposal_date)
                             then gle.debit
                        else 0 end), 0) as depreciation_amount_during_the_period
            FROM `tabGL Entry` gle
            JOIN `tabAsset` a on gle.against_voucher = a.name
            JOIN `tabAsset Category Account` aca on aca.parent = a.asset_category and aca.company_name = %(company)s
            JOIN `tabCompany` company on company.name = %(company)s
            WHERE a.docstatus=1 and a.company=%(company)s and a.purchase_date <= %(to_date)s
              and gle.debit != 0 and gle.is_cancelled = 0
              and gle.account = ifnull(aca.depreciation_expense_account, company.depreciation_expense_account)
              {condition}
            GROUP BY a.asset_name
            UNION
            SELECT a.asset_name,  
                   ifnull(sum(
                        case when ifnull(a.disposal_date, 0) != 0 and (a.disposal_date < %(from_date)s or a.disposal_date > %(to_date)s)
                        then 0 else a.opening_accumulated_depreciation end), 0) as accumulated_depreciation_as_on_from_date,
                   ifnull(sum(
                        case when a.disposal_date >= %(from_date)s and a.disposal_date <= %(to_date)s
                        then a.opening_accumulated_depreciation else 0 end), 0) as depreciation_eliminated_during_the_period,
                   0 as depreciation_amount_during_the_period
            FROM `tabAsset` a
            WHERE a.docstatus=1 and a.company=%(company)s and a.purchase_date <= %(to_date)s
              {condition}
            GROUP BY a.asset_name
        ) as results
        GROUP BY results.asset_name
        """.format(condition=condition),
        {"to_date": filters.to_date, "from_date": filters.from_date, "company": filters.company},
        as_dict=1,
    )

def get_columns(filters):
    return [
        {
            "label": _("Asset Category"),
            "fieldname": "asset_name",
            "fieldtype": "data",
            "options": "",
            "width": 120,
        },
        {
            "label": _("Cost as on") + " " + formatdate(filters.day_before_from_date),
            "fieldname": "cost_as_on_from_date",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Cost of New Purchase"),
            "fieldname": "cost_of_new_purchase",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Cost of Sold Asset"),
            "fieldname": "cost_of_sold_asset",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Cost of Scrapped Asset"),
            "fieldname": "cost_of_scrapped_asset",
            "fieldtype": "Currency",
            "width": 140,
        },
        {
            "label": _("Cost as on") + " " + formatdate(filters.to_date),
            "fieldname": "cost_as_on_to_date",
            "fieldtype": "Currency",
            "width": 140,
        },
		{
			"label": _("Accumulated Depreciation as on") + " " + formatdate(filters.day_before_from_date),
			"fieldname": "accumulated_depreciation_as_on_from_date",
			"fieldtype": "Currency",
			"width": 270,
		},
		{
			"label": _("Depreciation Amount during the period"),
			"fieldname": "depreciation_amount_during_the_period",
			"fieldtype": "Currency",
			"width": 240,
		},
		{
			"label": _("Depreciation Eliminated due to disposal of assets"),
			"fieldname": "depreciation_eliminated_during_the_period",
			"fieldtype": "Currency",
			"width": 300,
		},
		{
			"label": _("Accumulated Depreciation as on") + " " + formatdate(filters.to_date),
			"fieldname": "accumulated_depreciation_as_on_to_date",
			"fieldtype": "Currency",
			"width": 270,
		},
		{
			"label": _("Net Asset value as on") + " " + formatdate(filters.day_before_from_date),
			"fieldname": "net_asset_value_as_on_from_date",
			"fieldtype": "Currency",
			"width": 200,
		},
		{
			"label": _("Net Asset value as on") + " " + formatdate(filters.to_date),
			"fieldname": "net_asset_value_as_on_to_date",
			"fieldtype": "Currency",
			"width": 200,
		},
	]
