"""Customer API behaviour that depends on ERPNext v16 schema changes.

Run: bench --site <site> run-tests --app crm_application_plugin \\
        --module crm_application_plugin.tests.test_v16_customer_api
"""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from crm_application_plugin.api import customer as customer_api
from crm_application_plugin.patches import move_lead_source_index_to_utm_source


class TestLeadSourceList(FrappeTestCase):
    def setUp(self):
        for name, index in (("_TP Second", 9002), ("_TP First", 9001), ("_TP Hidden", -1)):
            frappe.get_doc({"doctype": "UTM Source", "name": name, "custom_index": index}).insert(
                ignore_permissions=True
            )

    def tearDown(self):
        frappe.db.rollback()

    def test_sources_come_from_utm_source_in_order(self):
        """Happy Path: visible sources are listed by index; negative ones are hidden."""
        frappe.local.form_dict = frappe._dict(search="_TP")
        customer_api.get_lead_source()
        self.assertEqual(frappe.local.response.http_status_code, 200)
        self.assertEqual([row.name for row in frappe.local.response.data], ["_TP First", "_TP Second"])

    def test_patch_rerun_keeps_edited_index(self):
        """Edge Case: running the patch again does not overwrite an index."""
        move_lead_source_index_to_utm_source.execute()
        self.assertEqual(frappe.db.get_value("UTM Source", "_TP First", "custom_index"), 9001)


class TestCreateCustomerSalutation(FrappeTestCase):
    """Customer lost its salutation field in v16, so it is kept on the Contact."""

    def _create(self, salutation, known):
        docs = []

        def get_doc(values):
            docs.append(values)
            return MagicMock()

        def exists(doctype, name):
            return doctype == "Salutation" and name in known

        with patch.object(frappe, "get_doc", side_effect=get_doc), patch.object(frappe.db, "exists", exists):
            customer_api.create_customer(
                customer_name="_TP Customer",
                mobile_number="9995550002",
                email_address="",
                address_line1="",
                address_line2="",
                city="",
                state="",
                pincode="",
                country="",
                boutique="",
                sales_person="",
                salutation=salutation,
                source="",
            )
        return {doc["doctype"]: doc for doc in docs}

    def test_salutation_saved_on_contact(self):
        """CRITICAL: the salutation sent by the mobile app is not lost."""
        docs = self._create("Mr", {"Mr"})
        self.assertEqual(docs["Contact"]["salutation"], "Mr")
        self.assertNotIn("salutation", docs["Customer"])

    def test_unknown_or_blank_salutation_is_left_empty(self):
        """Edge Case: a bad salutation must not fail after the Customer is saved."""
        for salutation in ("Not A Salutation", "", None):
            self.assertIsNone(self._create(salutation, {"Mr"})["Contact"]["salutation"])
