from flask import Flask, request, jsonify, Response, send_file,render_template
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import random
from datetime import datetime,date
from num2words import num2words

import pdfkit

# Path to the wkhtmltopdf executable
path_to_wkhtmltopdf = '/usr/bin/wkhtmltopdf'  # Update this to the path where wkhtmltopdf is installed

# Configure pdfkit to use the installed wkhtmltopdf binary
config = pdfkit.configuration(wkhtmltopdf=path_to_wkhtmltopdf)

class InvoiceResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()

        # Check for permission to retrieve invoices
        if not AppHelper.has_permission("list_invoice", db):
            return AppHelper.add_status_code({
                "status": 403,
                "message": "Permission Denied"
            })
        
        domain_name = request.args.get("domain_name")

        # Query invoices along with their items & product names
        get_invoices_query = """
            SELECT inv.id AS invoice_id,
                   inv.user_id,
                   inv.created_at,
                   inv.total_amount,
                   inv.paid_amount,
                   inv.is_paid,
                   inv.username,
                   inv.email,
                   inv.tax,
                   inv.sub_total,
                   inv.domain_name,
                   inv.remaining_amount,
                   inv.transaction_id,
                   inv.cgst,
                   inv.sgst,
                   prod.name AS product_name,
                   prod.id AS product_id,
                   items.quantity,
                   items.unitprice,
                   items.amount
            FROM rc_invoices inv
            LEFT JOIN rc_invoice_items items ON inv.id = items.invoice_id
            LEFT JOIN rc_products prod ON items.product_id = prod.id
        """

        params = []

        if domain_name:
            get_invoices_query += " WHERE inv.domain_name = %s "
            params.append(domain_name)

        get_invoices_query += " ORDER BY inv.created_at DESC"

        invoices = db.fetch_query(get_invoices_query, tuple(params))

        # Group invoices and their items
        response_map = {}
        for row in invoices:
            invoice_id = row[0]
            if invoice_id not in response_map:
                response_map[invoice_id] = {
                    "invoice_id": row[0],
                    "user_id": row[1],
                    "created_at": row[2].isoformat() if row[2] else None,
                    "total_amount": float(row[3]) if row[3] else 0.0,
                    "paid_amount": float(row[4]) if row[4] else 0.0,
                    "is_paid": row[5],
                    "username": row[6],
                    "email": row[7],
                    "tax": float(row[8]) if row[8] else 0.0,
                    "sub_total": float(row[9]) if row[9] else 0.0,
                    "domain_name": row[10],
                    "remaining_amount": float(row[11]) if row[11] else 0.0,
                    "transaction_id": row[12],
                    "cgst": float(row[13]) if row[13] else 0.0,
                    "sgst": float(row[14]) if row[14] else 0.0,
                    "items": []
                }

            # Add product item if available
            if row[15]:
                response_map[invoice_id]["items"].append({
                    "product_name": row[15],
                    "product_id": row[16],
                    "quantity": row[17],
                    "unitprice": float(row[18]) if row[18] else 0.0,
                    "amount": float(row[19]) if row[19] else 0.0
                })

        response_data = list(response_map.values())

        db.close_connection()
        return AppHelper.add_status_code({"status": 200, "data": response_data})




    @jwt_required()
    def post(self):
        db = AppHelper.get_db()

        # Check permission
        if not AppHelper.has_permission("create_invoice", db):
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        data = request.get_json()
        logwrite(f"testing: {data}")

        # Validate request data
        if not data or not isinstance(data, dict):
            return jsonify({"status": 400, "message": "Invalid input data format"}), 400

        required_fields = ["user_id", "total_amount", "paid_amount", "is_paid", "items", "tax", "sub_total", "domain_name", "username", "email"]
        for field in required_fields:
            if field not in data:
                return AppHelper.add_status_code({"status": 403, "message": f"Missing required field: {field}"})

        # Validate items array
        if not isinstance(data["items"], list) or len(data["items"]) < 1:
            return AppHelper.add_status_code({"status": 403, "message": "Invalid Items"})

        # Insert invoice into rc_invoices
        insert_invoice_query = """
            INSERT INTO rc_invoices (user_id, total_amount, paid_amount, is_paid, tax, sub_total, domain_name, username, email, remaining_amount, transaction_id, address, cgst, sgst)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id;
        """
        db.cursor.execute(insert_invoice_query, (
            data["user_id"],
            data["total_amount"],
            data["paid_amount"],
            data["is_paid"],
            data["tax"],
            data["sub_total"],
            data["domain_name"],
            data["username"],
            data["email"],
            data["remaining_amount"],
            data["transaction_id"],
            data["address"],
            data["cgst"],
            data["sgst"]
        ))
        invoice_id_row = db.cursor.fetchone()
        if not invoice_id_row:
            return AppHelper.add_status_code({"status": 500, "message": "Failed to create invoice"})
        invoice_id = invoice_id_row[0]

        logwrite(invoice_id)

        # Insert invoice items
        insert_item_query = """
            INSERT INTO rc_invoice_items (invoice_id, product_id, quantity, unitprice, amount)
            VALUES (%s, %s, %s, %s, %s);
        """
        for item in data["items"]:
            # Validate item fields
            item_required_fields = ["product_id", "quantity", "unitprice", "amount"]
            for item_field in item_required_fields:
                if item_field not in item:
                    return AppHelper.add_status_code({"status": 403, "message": f"Missing required field in item: {item_field}"})

            db.cursor.execute(insert_item_query, (
                invoice_id,
                item["product_id"],
                item["quantity"],
                item["unitprice"],
                item["amount"]
            ))

        # Commit all changes
        #db.conn.commit()
        db.connection.commit()
        return AppHelper.add_status_code({"status": 200, "message": f"successfully, Invoice created: {invoice_id}"})

         
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()

        # 🔐 Permission check
        if not AppHelper.has_permission("update_invoice", db):
            return AppHelper.add_status_code({
                "status": 403,
                "message": "Permission Denied"
            })

        data = request.get_json()

        if not data or not isinstance(data, dict):
            return AppHelper.add_status_code({
                "status": 400,
                "message": "Invalid input data"
            })

        # ✅ Required fields
        required_fields = [
            "invoice_id", "user_id", "total_amount",
            "paid_amount", "is_paid", "items",
            "tax", "sub_total", "cgst", "sgst"
        ]

        for field in required_fields:
            if field not in data:
                return AppHelper.add_status_code({
                    "status": 400,
                    "message": f"Missing field: {field}"
                })

        if not isinstance(data["items"], list) or not data["items"]:
            return AppHelper.add_status_code({
                "status": 400,
                "message": "Invalid items"
            })

        try:
            # ================= TRANSACTION START =================
            db.begin()

            # 🔹 1. Update Invoice
            update_invoice_query = """
                UPDATE rc_invoices
                SET user_id=%s, total_amount=%s, paid_amount=%s,
                    is_paid=%s, tax=%s, sub_total=%s,
                    cgst=%s, sgst=%s
                WHERE id=%s;
            """
            db.execute_query(update_invoice_query, (
                data["user_id"],
                data["total_amount"],
                data["paid_amount"],
                data["is_paid"],
                data["tax"],
                data["sub_total"],
                data["cgst"],
                data["sgst"],
                data["invoice_id"]
            ))

            # 🔹 2. Update Invoice Items
            db.execute_query(
                "DELETE FROM rc_invoice_items WHERE invoice_id=%s;",
                (data["invoice_id"],)
            )

            insert_item_query = """
                INSERT INTO rc_invoice_items
                (invoice_id, product_id, quantity, unitprice, amount)
                VALUES (%s, %s, %s, %s, %s);
            """

            for item in data["items"]:
                db.execute_query(insert_item_query, (
                    data["invoice_id"],
                    item["product_id"],
                    item["quantity"],
                    item["unitprice"],
                    item["amount"]
                ))

            # ================= DID ALLOCATION =================

            limit_val = int(data.get("limit_val", 0))
            did_series = str(data.get("did_number", ""))   # 888 / 777 / 666
            payment_status = data.get("is_paid")

            inserted_dids = []
            skipped_dids = []

            if (
                limit_val > 0
                and did_series
                and payment_status in ["paid", "partial"]
            ):
                # 🔹 3. Select FREE DID
                select_did_query = """
                    SELECT id, did_number
                    FROM rc_didnumber
                    WHERE status='free'
                      AND did_number LIKE %s
                    ORDER BY id ASC
                    LIMIT %s;
                """
                did_list = db.fetch_all(
                    select_did_query,
                    (f"{did_series}%", limit_val)
                )

                if not did_list:
                    db.rollback()
                    return AppHelper.add_status_code({
                        "status": 400,
                        "message": f"No free DID available for {did_series} series"
                    })

                insert_did_resource_query = """
                    INSERT INTO rc_redirect_did
                    (user_id, didnumber, status)
                    VALUES (%s, %s, %s);
                """

                for did in did_list:
                    # 🔹 Duplicate check
                    exists = db.fetch_one(
                        "SELECT id FROM rc_redirect_did WHERE didnumber=%s LIMIT 1;",
                        (did["id"],)
                    )

                    if exists:
                        skipped_dids.append(did["didnumber"])
                        continue

                    db.execute_query(insert_did_resource_query, (
                        data["user_id"],
                        did["didnumber"],
                        "True"
                    ))

                    inserted_dids.append(did)

                # 🔹 Update DID status (only inserted)
                if inserted_dids:
                    did_ids = tuple(d["id"] for d in inserted_dids)
                    update_status_query = f"""
                        UPDATE rc_didnumber
                        SET status='allocated'
                        WHERE id IN ({','.join(['%s'] * len(did_ids))});
                    """
                    db.execute_query(update_status_query, did_ids)

            # ================= TRANSACTION COMMIT =================
            db.commit()

            return AppHelper.add_status_code({
                "status": 200,
                "message": "Invoice updated & DID allocation completed",
                "did_inserted": [d["did_number"] for d in inserted_dids],
                "did_skipped": skipped_dids
            })

        except Exception as e:
            db.rollback()
            return AppHelper.add_status_code({
                "status": 500,
                "message": "Server Error",
                "error": str(e)
            })
        

class GetInvoiceItems(Resource):
    @jwt_required()
    def get(self): # Fetch one record or multiple records
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_invoice", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            invoice_id = request.args.get('invoice_id')
            if not invoice_id:
                return AppHelper.add_status_code({"status": 400, "message": "invoice_id field is missing"})
            
            query = """
                SELECT rii.id, rii.product_id, rc_products.name, rii.quantity, rii.unitprice, rii.amount
                FROM rc_invoice_items rii
                JOIN rc_products ON rii.product_id = rc_products.id
                WHERE rii.invoice_id = %s
            """
            items = db.fetch_query(query, (invoice_id,))
            res = [
                {
                    "id": item[0],
                    "product_id": item[1],
                    "name": item[2],
                    "quantity": item[3],
                    "unitprice": item[4],
                    "amount": item[5]
                }
                for item in items
            ]
            
            return AppHelper.add_status_code({"status": 200, "data": res})
        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})
        finally:
            db.close_connection() 

# class GenerateInvoicePDF(Resource):
#     def get(self):
#         #Render HTML template
#         html_content = render_template('invoice_template.html')
      
#         # Generate PDF
#         pdfkit.from_string(html_content, 'invoice.pdf', configuration=config)
      
#         # Return the generated PDF as response
#         return send_file('invoice.pdf', as_attachment=True, mimetype='application/pdf') 

class GenerateInvoicePDF(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()

        # invoice_id from URL
        invoice_id = request.args.get("invoice_id")
        #print("Invoice ID:", invoice_id)
        if not invoice_id:
            return AppHelper.add_status_code({"status": 400, "message": "invoice_id is required"})

        # Fetch invoice details
        invoice_query = """
            SELECT rc_invoices.id, rc_invoices.total_amount, rc_invoices.paid_amount,
                rc_invoices.tax, rc_invoices.sub_total, rc_invoices.username, rc_invoices.address,
                rc_invoices.created_at, rc_invoices.remaining_amount
            FROM rc_invoices
            WHERE rc_invoices.id = %s
        """
        # print("Invoice Data:", invoice_query)
        invoice_data = db.fetch_query(invoice_query, (int(invoice_id),))
        print("Invoice Data:", invoice_data, flush=True)
        if not invoice_data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 404, "message": "Invoice not found"})

        invoice_row = invoice_data[0]

        # Fetch invoice items
        items_query = """
            SELECT rc_products.name, rc_products.description, rii.quantity, rii.unitprice, rii.amount
            FROM rc_invoice_items rii
            JOIN rc_products ON rc_products.id = rii.product_id
            WHERE rii.invoice_id = %s
        """
        print("Get Data:", items_query)
        items = db.fetch_query(items_query, (invoice_id,))
        print("Get Data:", items)
        db.close_connection()

        # Prepare data for template
        context = {
            "invoice_id": invoice_row[0],
            "total_amount": invoice_row[1],
            "total_amount_in_words": f"{num2words(int(invoice_row[1]), lang='en_IN').title()} Rupees Only",
            "paid_amount": invoice_row[2],
            "tax": invoice_row[3],
            "sub_total": invoice_row[4],
            "username": invoice_row[5],
            "address": invoice_row[6],
            "created_at": invoice_row[7].strftime("%d-%m-%Y"),
            "remaining_amount": invoice_row[8],
            "items": [
                {
                    "name": item[0],
                    "description": item[1],
                    "quantity": item[2],
                    "unitprice": item[3],
                    "amount": item[4]
                } for item in items
            ]
        }

        # Render template with dynamic data
        html_content = render_template('invoice_template.html', **context)

        # Generate PDF
        pdfkit.from_string(html_content, 'invoice.pdf', configuration=config)

        # Return file
        return send_file('invoice.pdf', as_attachment=True, mimetype='application/pdf')

      


