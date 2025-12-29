from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import random
import string
import os

class ChangeProfilePassword(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        
        if not AppHelper.has_permission("update_profile_password", db):
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        
        data = request.get_json()
        update_query = "UPDATE rc_users SET "
        update_values = []
        
        if 'id' not in data:
            return AppHelper.add_status_code({"status": 400, "message": "User ID field is missing"})
        
        user_id = data['id']
        
        if 'old_password' not in data or 'new_password' not in data or 'confirm_password' not in data:
            return AppHelper.add_status_code({"status": 400, "message": "Old password, new password, and confirm password fields are required"})
        
        # Retrieve current password from the database
        user_query = f"SELECT password FROM rc_users WHERE id = {user_id}"
        user = db.fetch_query(user_query)
        
        if not user:
            return AppHelper.add_status_code({"status": 404, "message": "User not found"})
        
        # Ensure user is a list and has at least one result
        if not isinstance(user, list) or not user:
            return AppHelper.add_status_code({"status": 404, "message": "User not found!"})
        
        # Debug information
        print("User query result:", user)
        
        old_password = data['old_password']
        new_password = data['new_password']
        confirm_password = data['confirm_password']
        
        # Verify old password
        if user[0][0] != old_password:
            return AppHelper.add_status_code({"status": 400, "message": "Old password is incorrect"})
        
        # Validate new password and confirm password
        if new_password != confirm_password:
            return AppHelper.add_status_code({"status": 400, "message": "New password and confirm password do not match"})
        
        # Append the new password to the update values
        update_values.append(f"password='{new_password}'")
        
        # Update extension if provided
        if 'extension' in data:
            extension = data['extension']
            update_values.append(f"extension='{extension}'")
        
        if not update_values:
            return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
        
        update_query += ', '.join(update_values)
        update_query += f" WHERE id = {user_id}"
        
        if db.execute_query(update_query):
            return AppHelper.add_status_code({"status": 200, "message": "Password and extension updated successfully"})
        else:
            return AppHelper.add_status_code({"status": 500, "message": "Password update failed"})