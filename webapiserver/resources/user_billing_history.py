from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class UserBillingHistory(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("list_userbilling_history", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            user_id = get_jwt_identity()  # Get user_id from the JWT token
            
            # Query to fetch user billing history along with the name of the user who added the billing
            query = """SELECT rbh.id, rbh.user_id, rbh.topup, rbh.added_by, rbh.added_date, 
                              billed_user.username as billed_username, added_user.username as added_by_username
                       FROM rc_billing_history as rbh
                       LEFT JOIN rc_users AS billed_user ON rbh.user_id = billed_user.id
                       LEFT JOIN rc_users AS added_user ON rbh.added_by = added_user.id
                       WHERE rbh.user_id = %s
                       ORDER BY rbh.id DESC"""
            
            usrbillings = db.fetch_query(query, (user_id,))
            
            # Processing the result into a structured response
            res = [{'id': userbilling[0], 'user_id': userbilling[1], 'topup': userbilling[2],
                    'added_by': userbilling[6], 'added_date': userbilling[4],
                    'username': userbilling[5]} for userbilling in usrbillings]
            
            return AppHelper.add_status_code({"status": 200, "data": res})
        
        except Exception as e:
            print(f"Failed to list user. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to list user"})
