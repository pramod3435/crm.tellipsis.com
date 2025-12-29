from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime, timedelta


class Login(Resource):
    def post(self):
        data_dict = {}
        data = request.get_json()

        if "username" not in data:
            return AppHelper.add_status_code({"status": 403, "message": "Missing username mandatory field"})
        
        if "password" not in data:
            return AppHelper.add_status_code({"status": 403, "message": "Missing password mandatory field"})
        
        username = data['username']
        entered_password = data['password']
        
        query = f"""
                SELECT u.attempts, u.lock_time, r.name as role_name 
                FROM rc_users u 
                JOIN rc_roles r ON u.role_id = r.id 
                WHERE u.username = '{username}'
            """
        db_connection = AppHelper.get_db()
        user_data = db_connection.fetch_query(query)
        
        if user_data:
            attempts_count = user_data[0][0]
            lock_time = user_data[0][1]
            role_name = user_data[0][2]
        else:
            attempts_count = 0
            lock_time = None
            role_name = ""
        
        current_time = datetime.now()

        # Check if account is temporarily locked
        if lock_time and role_name.lower() != 'superadmin':
            lock_expiry_time = lock_time + timedelta(minutes=10)
            if current_time < lock_expiry_time:
                return AppHelper.add_status_code({
                    "status": 403,
                    "message": "Your account has been temporarily blocked due to multiple failed login attempts. Please try after 10 Minutes."
                })
            else:
                # Reset lock time and attempts count if lock time has expired
                reset_query = f"UPDATE rc_users SET attempts = 0, lock_time = NULL WHERE username = '{username}'"
                db_connection.execute_query(reset_query)
        
        # Check if account is permanently locked
        if attempts_count >= 5 and role_name.lower() != 'superadmin':
            return AppHelper.add_status_code({
                "status": 403,
                "message": "Your account is permanently locked. Please contact the admin."
            })
        
        # Increment login attempt count in the database
        attempts_count += 1
        update_query = f"UPDATE rc_users SET attempts = {attempts_count} WHERE username = '{username}'"
        db_connection.execute_query(update_query)
        
        # Temporarily block account after multiple failed login attempts
        if attempts_count > 3 and role_name.lower() != 'superadmin':
            lock_query = f"UPDATE rc_users SET lock_time = '{current_time}' WHERE username = '{username}'"
            db_connection.execute_query(lock_query)
            return AppHelper.add_status_code({
                "status": 403,
                "message": "Your account has been temporarily blocked due to multiple failed login attempts. Please try after 10 Minutes."
            })
        # Fetch user details
        query = f"""SELECT rc_users.id, username, emailid, rc_roles.name, rc_roles.id, rc_users.is_active, rc_users.description, rc_users.amount
                    FROM rc_users 
                    JOIN rc_roles ON rc_users.role_id = rc_roles.id
                    WHERE username = '{username}' 
                    AND password = '{entered_password}'
                """
        user_data = db_connection.fetch_query(query)

        if not user_data:
            db_connection.close_connection()
            return AppHelper.add_status_code({"status": 401, "message": "Invalid Credentials"})

        uid, user_name, user_email, user_role, role_id, is_active, description, amount = user_data[0]

        # NEW CONDITIONS ADDED FOR is_active
        if is_active == 'f':
            return AppHelper.add_status_code({"status": 403, "message": "Your account is Deactive. Please contact the administrator."})
        
        if is_active == 's':
            return AppHelper.add_status_code({"status": 403, "message": "Your account is Suspended. Please contact the administrator."})
        
        if is_active == 'n':
            return AppHelper.add_status_code({"status": 403, "message": "Your account is Not Renewal. Please contact the administrator."})

        # Get role permissions
        permissions = AppHelper.get_role_permissions(role_id, db_connection)

        query = f"SELECT feature FROM rc_blocked_features WHERE user_id={uid}"
        blocked_features = db_connection.fetch_query(query)
        flattened_features = [feature for sublist in blocked_features for feature in sublist]

        # Reset login attempts on successful login
        update_query = f"UPDATE rc_users SET attempts = 0, lock_time = NULL WHERE username = '{username}'"
        db_connection.execute_query(update_query)

        data_dict['uid'] = uid
        data_dict['user_name'] = user_name
        data_dict['user_email'] = user_email
        data_dict['user_role'] = user_role
        data_dict['permissions'] = permissions
        data_dict['blocked_features'] = flattened_features
        data_dict['amount'] = amount

        data_dict['status'] = 200
        data_dict['message'] = 'Login Successfully.'
        data_dict['access_token'] = create_access_token(identity=uid)

        db_connection.close_connection()
        response = AppHelper.add_status_code(data_dict)
        response.set_cookie('access_token_cookie', data_dict['access_token'], domain='.tellipsis.com', secure=False)

        return response


    @jwt_required()
    def get(self):
        current_user = get_jwt_identity() 
        return AppHelper.add_status_code({"status":200,"message":f"Logged in as {current_user}"})
        

class Logout(Resource):
    @jwt_required()
    def post(self):
        current_user = get_jwt_identity() 
        logwrite(f"Logout user {current_user}")
        response = AppHelper.add_status_code({"status":200,"message": "Logout successfull"})
        response.delete_cookie('access_token_cookie')
        return response
        

