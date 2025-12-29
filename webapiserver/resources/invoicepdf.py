from flask import Flask, request, jsonify, Response, send_file
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime
import random

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from io import BytesIO

class InvoiceGenerate(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_role",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        
        styles = getSampleStyleSheet()
        story = []
        
        # Define the invoice data (this could be passed as arguments or pulled from a database)
        invoice_data = {
            'bill_to': 'John Doe',
            'address': '456 Client Avenue\nCity, State, ZIP',
            'phone': '(098) 765-4321',
            'email': 'johndoe@example.com',
            'invoice_number': 'INV-1001',
            'invoice_date': '2024-06-01',
            'due_date': '2024-06-15',
            'items': [
                {'description': 'Bucket', 'quantity': '5', 'unit_price': 'Rs/ 40,000', 'tax':'18%', 'amount': 'Rs/ 47,200'},
                {'description': 'DID/TFN Number', 'quantity': '2', 'unit_price': 'Rs/ 10,000', 'Tax':'18%', 'amount': 'Rs/ 11,800'},
                {'description': 'Extension', 'quantity': '1', 'unit_price': 'Rs/ 3,000', 'Tax':'18%', 'amount': 'Rs/ 3,360'}
            ],
            'subtotal': '$1,050',
            'tax': '$105',
            'total': '$1,155'
        }
        
        # Create the header section
        story.append(Paragraph(f"<b>Bill To:</b><br/>{invoice_data['bill_to']}<br/>{invoice_data['address']}<br/>Phone: {invoice_data['phone']}<br/>Email: {invoice_data['email']}", styles['Normal']))
        story.append(Spacer(1, 12))
        story.append(Paragraph(f"Invoice Number: <b>{invoice_data['invoice_number']}</b>", styles['Normal']))
        story.append(Paragraph(f"Invoice Date: {invoice_data['invoice_date']}", styles['Normal']))
        story.append(Paragraph(f"Due Date: {invoice_data['due_date']}", styles['Normal']))
        story.append(Spacer(1, 12))
        
        # Create the table for items 
        table_data = [
            ['Item Name', 'Quantity', 'Price/Unit', 'Amount']
        ]
        
        for item in invoice_data['items']:
            table_data.append([item['description'], item['quantity'], item['unit_price'], item['amount']])
        
        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ])
        
        table = Table(table_data)
        table.setStyle(table_style)
        
        story.append(table)
        story.append(Spacer(1, 12))
        
        # Add total calculations
        story.append(Paragraph(f"Subtotal: {invoice_data['subtotal']}", styles['Normal']))
        story.append(Paragraph(f"Tax (10%): {invoice_data['tax']}", styles['Normal']))
        story.append(Paragraph(f"<b>Total: {invoice_data['total']}</b>", styles['Normal']))
        
        # Build the PDF
        doc.build(story)
        
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name='invoice.pdf', mimetype='application/pdf')
         

    
