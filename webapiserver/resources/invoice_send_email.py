from flask import request, render_template
from flask_restful import Resource
from flask_jwt_extended import jwt_required
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from num2words import num2words
import pdfkit
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os


class InvoiceSendEmail(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            data = request.json
            email_id = data.get('email_id')
            invoice_id = data.get('invoice_id')

            if not email_id:
                return AppHelper.add_status_code({"status": 400, "message": "email_id is required"})
            if not invoice_id:
                return AppHelper.add_status_code({"status": 400, "message": "invoice_id is required"})

            # Check if the user exists
            query = "SELECT id, username FROM rc_invoices WHERE email = %s"
            user = db.fetch_query(query, (email_id,))
            if not user:
                return AppHelper.add_status_code({"status": 404, "message": "Email not found"})
            user_id, username = user[0]

            # Fetch invoice details
            invoice_query = """
                SELECT id, user_id, total_amount, paid_amount, is_paid, tax, sub_total, username, domain_name, email, remaining_amount, transaction_id, address, created_at
                FROM rc_invoices
                WHERE id = %s
            """
            invoice_data = db.fetch_query(invoice_query, (int(invoice_id),))
            if not invoice_data:
                return AppHelper.add_status_code({"status": 404, "message": "Invoice not found"})
            invoice_row = invoice_data[0]

            # Fetch items
            items_query = """
                SELECT rc_products.name, rc_products.description, rii.quantity, rii.unitprice, rii.amount
                FROM rc_invoice_items rii
                JOIN rc_products ON rc_products.id = rii.product_id
                WHERE rii.invoice_id = %s
            """
            items = db.fetch_query(items_query, (invoice_id,))
            db.close_connection()

            # Prepare context
            context = {
                "invoice_id": invoice_row[0],                 # id
                "total_amount": invoice_row[2],               # total_amount
                "total_amount_in_words": f"{num2words(int(invoice_row[2]), lang='en_IN').title()} Rupees Only",
                "paid_amount": invoice_row[3],                # paid_amount
                "tax": invoice_row[5],                        # tax
                "sub_total": invoice_row[6],                  # sub_total
                "username": invoice_row[7],                   # username
                "domain_name": invoice_row[8],                # domain_name
                "email": invoice_row[9],                      # email
                "remaining_amount": invoice_row[10],          # remaining_amount
                "transaction_id": invoice_row[11],            # txn id
                "address": invoice_row[12],                   # address
                "created_at": invoice_row[13].strftime("%d-%m-%Y"),  # created_at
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

            # Generate PDF
            html_content = render_template('invoice_template.html', **context)
            pdf_file = f"invoice_{invoice_id}.pdf"
            config = pdfkit.configuration(wkhtmltopdf="/usr/bin/wkhtmltopdf")  # adjust path if needed
            pdfkit.from_string(html_content, pdf_file, configuration=config)

            # Send email with PDF
            subject = f"Invoice #{invoice_id}"
            body = f"Hi {username},\n\nPlease find attached your invoice #{invoice_id}.\n\nThanks,\nTellipsis Team"

            if send_email(email_id, subject, body, pdf_file):
                # cleanup
                if os.path.exists(pdf_file):
                    os.remove(pdf_file)
                return AppHelper.add_status_code({"status": 200, "message": "Invoice sent successfully"})
            else:
                return AppHelper.add_status_code({"status": 500, "message": "Failed to send invoice email"})

        except Exception as e:
            logwrite(f"Failed to send invoice email. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})
        finally:
            db.close_connection()


def send_email(to_email, subject, body, attachment_path=None):
    try:
        sender_email = "noreply@tellipsis.com"     # ✅ replace with your email
        sender_password = "dzrqndkhhbdacvhc"            # ✅ replace with app password / SMTP password
        smtp_server = "smtp.gmail.com"              # ✅ replace if not using Gmail
        smtp_port = 587

        # Create email
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        # Attach file if present
        if attachment_path:
            with open(attachment_path, "rb") as f:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename={os.path.basename(attachment_path)}'
                )
                msg.attach(part)

        # Send email
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()

        return True
    except Exception as e:
        logwrite(f"Error sending email: {str(e)}")
        print("Email send error >>>", str(e))
        return False
