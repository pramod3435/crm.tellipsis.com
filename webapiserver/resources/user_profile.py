from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class UserProfile(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("user_profile", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        conditions = []
        user_id = request.args.get('id')
        query = f"""SELECT * FROM rc_users
                """
        conditions = []
        if user_id:
            conditions.append(f"id = {user_id}")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY id DESC"
        userprofiles = db.fetch_query(query)
        res = [{
            'id': profile[0],
            'username': profile[1],
            'emailid': profile[2],
            'role_id': profile[4],
            'is_active': profile[5],
            'created_date': profile[6],
            'updated_date': profile[7],
            'service_type': profile[8],
            'extensions_limit': profile[9],
            'reseller_id': profile[10]
        } for profile in userprofiles]
        
        return AppHelper.add_status_code({"status": 200, "data": res})