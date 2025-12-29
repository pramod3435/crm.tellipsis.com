from flask import Flask, request, jsonify
from flask_restful import Resource
from flask_jwt_extended import jwt_required
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class ProductResource(Resource):

    @jwt_required()
    def get(self):
        try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("list_product", db):
              return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

           query = "SELECT id, name, price, description FROM rc_products ORDER BY id"
           result = db.fetch_query(query)
           product = [{'id': row[0], 'name': row[1], 'price': row[2], 'description': row[3]} for row in result]
           return AppHelper.add_status_code({"status": 200, "data": product})
        except Exception as e:
           logwrite(f"Product Get Error:{str(e)}")
           return AppHelper.add_status_code({"status": 500, "message": "Fetch product rows failed"})
        finally:
           db.close_connection()

    @jwt_required()
    def post(self):
        try:
            db = AppHelper.get_db()

            if not AppHelper.has_permission("create_product", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            name = data.get('name')
            price = data.get('price')
            description = data.get('description', '')

            if not name or price is None:
                return AppHelper.add_status_code({"status": 400, "message": "Name and price are required"})

            query = """
                INSERT INTO rc_products (name, price, description)
                VALUES (%s, %s, %s)
                RETURNING id
            """
            db.execute_query(query, (name, price, description))
            product_id = db.cursor.fetchone()[0]
            logwrite(f"Product {product_id} created successfully")
            return AppHelper.add_status_code({"status": 200, "message": "Product created successfully", "product_id": product_id})
        except Exception as e:
            logwrite(f"POST Product Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Product creation failed"}) 
        finally:
            db.close_connection()
  

    @jwt_required()
    def put(self):
        try:
            db = AppHelper.get_db()

            if not AppHelper.has_permission("update_product", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            name = data.get('name')
            price = data.get('price')
            description = data.get('description')
            product_id = data.get('id')

            if not product_id:
                return AppHelper.add_status_code({"status": 400, "message": "id field required"})

            if not name or price is None:
                return AppHelper.add_status_code({"status": 400, "message": "Name and price are required"})

            query = """
                UPDATE rc_products
                SET name = %s, price = %s, description = %s
                WHERE id = %s
            """
            db.execute_query(query, (name, price, description, product_id))
            return AppHelper.add_status_code({"status": 200, "message": "Product updated successfully", "product_id": product_id})
        except Exception as e:
            logwrite(f"PUT Product Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Product updation failed"}) 
        finally:
            db.close_connection()
