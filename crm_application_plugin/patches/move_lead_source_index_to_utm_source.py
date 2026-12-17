"""
Carry the mobile app's lead source order over to UTM Source.

ERPNext v16 deletes the Lead Source doctype after copying its records to UTM Source, but
not the site's custom_index field, which orders and hides sources in the mobile app.
Frappe leaves the old table in place, so the values can still be read from there.

Only untouched (0) targets are filled, so a re-run keeps later edits.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
    # Fixtures sync after patches, so the column has to be created here first.
    create_custom_fields(
        {
            "UTM Source": [
                {
                    "fieldname": "custom_index",
                    "fieldtype": "Int",
                    "label": "Index",
                    "insert_after": "description",
                }
            ]
        }
    )

    if not frappe.db.table_exists("Lead Source") or not frappe.db.has_column("Lead Source", "custom_index"):
        return

    # Plain SQL: the query builder leaves the SET column unqualified, which is ambiguous
    # here because both tables have custom_index.
    frappe.db.sql(
        """
        UPDATE `tabUTM Source` us
        INNER JOIN `tabLead Source` ls ON ls.name = us.name
        SET us.custom_index = ls.custom_index
        WHERE us.custom_index = 0 AND ls.custom_index IS NOT NULL
        """
    )
