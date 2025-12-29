from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class BillingHistoryResources(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            # Check permissions
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            data = request.get_json()
            from_date = data.get('from_date')
            to_date = data.get('to_date')
            user_id = data.get('user_id')
            reseller_id = data.get('reseller_id')
            #user_id = data.get('user_id')
            
            # Construct the base query
            query = f"""
                SELECT b.id, b.user_id, u1.username AS added_by_username, u2.username AS username,
                       b.topup, b.added_by, b.added_date, u2.reseller_id, u3.username AS reseller_name
                FROM rc_billing_history b
                LEFT JOIN rc_users u1 ON b.added_by = u1.id
                LEFT JOIN rc_users u2 ON b.user_id = u2.id
                LEFT JOIN rc_users u3 ON u2.reseller_id = u3.id
            """
            
            conditions = []
            
            # Add date conditions if provided
            if from_date and to_date:
                conditions.append(f"DATE(b.added_date) BETWEEN '{from_date}' AND '{to_date}'")

            if user_id:
                conditions.append(f"b.user_id='{user_id}'")

            if reseller_id:
                conditions.append(f"u2.reseller_id='{reseller_id}'")        
            
            # Add user_id condition if provided
            #if user_id:
             #   conditions.append(f"u2.id = {user_id}")
            
            # Check if the user is a reseller
            if AppHelper.is_reseller(db):
                reseller_id = get_jwt_identity()
                conditions.append(f"u2.reseller_id = {reseller_id}")
            
            # Append conditions to the query if there are any 
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            
            query += " ORDER BY b.added_date DESC"
            print("Generated Query:", query)
            logwrite(f"Generated Query: {query}")
            records = db.fetch_query(query) 
            
            if not records:
                return AppHelper.add_status_code({"status": 404, "message": "No records found"})
            
            res = [{
                'id': record[0],
                'user_id': record[1],
                'added_by': record[2],
                'username': record[3],  # Username of the user who added the record
                'topup': record[4],
                'added_date': record[6],
                'reseller_id': record[7],
                'reseller_name': record[8]
            } for record in records]
            
            return AppHelper.add_status_code({"status": 200, "data": res})
        
        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})
        
        finally:
            db.close_connection()
