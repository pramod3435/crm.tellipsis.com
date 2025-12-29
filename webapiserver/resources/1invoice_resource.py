from flask import Flask, request, jsonify, Response, send_file,render_template
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import random
from datetime import datetime,date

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
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        # Get form data from POST request
        form_data = request.form

        # Retrieve from_date and to_date from form data
        from_date = form_data.get("from_date")
        to_date = form_data.get("to_date")

        # Set default values for from_date and to_date if not provided
        if not from_date:
            from_date = date.today().isoformat()  # Default to today's date in ISO format
        if not to_date:
            to_date = date.today().isoformat()    # Default to today's date in ISO format

        # Validate and parse date inputs
        try:
            from_date = datetime.strptime(from_date, "%Y-%m-%d").date()
            to_date = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Invalid date format. Use YYYY-MM-DD."})

        # Construct the base query
        get_invoices_query = """
            SELECT rc_invoices.id, user_id, rc_invoices.created_at, total_amount, paid_amount, is_paid,username,
                   tax,sub_total
            FROM rc_invoices JOIN rc_users ON rc_users.id=rc_invoices.user_id
            WHERE DATE(rc_invoices.created_at) BETWEEN %s AND %s
        """

        #formatted_query = get_invoices_query % (from_date, to_date)
        #print("Query:", formatted_query) 

        # Execute the query
        invoices = db.fetch_query(get_invoices_query, (from_date, to_date))

        # Prepare response data
        response_data = []
        for invoice in invoices:
            response_data.append({
                "invoice_id": invoice[0],
                "user_id": invoice[1],
                "created_at": invoice[2].isoformat(),  # Convert timestamp to ISO format string
                "total_amount": float(invoice[3]),
                "paid_amount": float(invoice[4]),
                "is_paid": bool(invoice[5]),
                "username":invoice[6],
                "tax":invoice[7],
                "sub_total":invoice[8]
            })

        db.close_connection()
        return AppHelper.add_status_code({"status": 200, "data": response_data})


    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        
        # Check for permission to create an invoice
        if not AppHelper.has_permission("create_invoice", db):
           return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        
        data = request.get_json()

        # Validate input data
        if not data or not isinstance(data, dict):
           return jsonify({"status": 400, "message": "Invalid input data format"}), 400
        
        required_fields = ["user_id", "total_amount", "paid_amount", "is_paid", "items", "tax", "sub_total"]
        
        for field in required_fields:
            if field not in data:
               return AppHelper.add_status_code({"status": 403, "message": f"Missing required field: {field}"})

        # Validate items array
        if not isinstance(data["items"], list) or len(data["items"]) < 1:
           return AppHelper.add_status_code({"status": 403, "message": "Invalid Items"})
        
        # Insert the invoice into the rc_invoices table
        insert_invoice_query = """
            INSERT INTO rc_invoices (user_id, total_amount, paid_amount, is_paid,tax,sub_total)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id;
        """
        db.execute_query(insert_invoice_query, (
            data["user_id"],
            data["total_amount"],
            data["paid_amount"],
            data["is_paid"],
            data["tax"],
            data["sub_total"]
        ))
        invoice_id = db.cursor.fetchone()[0]
        logwrite(invoice_id)           
        # Insert the invoice items into the rc_invoice_items table
        insert_item_query = """
            INSERT INTO rc_invoice_items (invoice_id, product_id, quantity, unitprice, amount)
            VALUES (%s, %s, %s, %s, %s);
        """
        for item in data["items"]:
            # Validate each item
            item_required_fields = ["product_id", "quantity", "unitprice", "amount"]
            for item_field in item_required_fields:
                if item_field not in item:
                    return AppHelper.add_status_code({"status": 403, "message": f"Missing required field in item: {item_field}"})
            
            db.execute_query(insert_item_query, (
                invoice_id,
                item["product_id"],
                item["quantity"],
                item["unitprice"],
                item["amount"]
            ))
        
        return AppHelper.add_status_code({"status": 200, "message": f"successfully,Invoice created: {invoice_id}"})
         
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()

        # Check for permission to update an invoice
        if not AppHelper.has_permission("update_invoice", db):
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        data = request.get_json()

        # Validate input data
        if not data or not isinstance(data, dict):
            return AppHelper.add_status_code({"status": 400, "message": "Invalid input data format"})

        required_fields = ["invoice_id", "user_id", "total_amount", "paid_amount", "is_paid", "items", "tax","sub_total"]

        for field in required_fields:
            if field not in data:
                return AppHelper.add_status_code({"status": 403, "message": f"Missing required field: {field}"})

        # Validate items array
        if not isinstance(data["items"], list) or len(data["items"]) < 1:
            return AppHelper.add_status_code({"status": 403, "message": "Invalid Items"})

        # Update the invoice in the rc_invoices table
        update_invoice_query = """
            UPDATE rc_invoices
            SET user_id = %s, total_amount = %s, paid_amount = %s, is_paid = %s,tax=%s,sub_total=%s
            WHERE id = %s;
        """
        db.execute_query(update_invoice_query, (
            data["user_id"],
            data["total_amount"],
            data["paid_amount"],
            data["is_paid"],
            data["invoice_id"],
            data["tax"],
            data["sub_total"]
        ))

        # Delete old items and insert new items into the rc_invoice_items table
        delete_items_query = "DELETE FROM rc_invoice_items WHERE invoice_id = %s;"
        db.execute_query(delete_items_query, (data["invoice_id"],))

        insert_item_query = """
            INSERT INTO rc_invoice_items (invoice_id, product_id, quantity, unitprice, amount)
            VALUES (%s, %s, %s, %s, %s);
        """
        for item in data["items"]:
            # Validate each item
            item_required_fields = ["product_id", "quantity", "unitprice", "amount"]
            for item_field in item_required_fields:
                if item_field not in item:
                    return AppHelper.add_status_code({"status": 403, "message": f"Missing required field in item: {item_field}"})

            db.execute_query(insert_item_query, (
                data["invoice_id"],
                item["product_id"],
                item["quantity"],
                item["unitprice"],
                item["amount"]
            ))

        return AppHelper.add_status_code({"status": 200, "message": f"Successfully updated invoice: {data['invoice_id']}"})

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

class GenerateInvoicePDF(Resource):
    def get(self):
        #Render HTML template
        html_content = render_template('invoice_template.html')
      
        # Generate PDF
        pdfkit.from_string(html_content, 'invoice.pdf', configuration=config)
      
        # Return the generated PDF as response
        return send_file('invoice.pdf', as_attachment=True, mimetype='application/pdf')        
      


