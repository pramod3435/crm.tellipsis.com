import base64
from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import reqparse,Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from psycopg2 import IntegrityError  
from datetime import datetime, timezone
import psycopg2

import csv
import psutil
import random
import io
from io import BytesIO
from werkzeug.utils import secure_filename

class PromotionalResource(Resource):
    @jwt_required()
    def get(self):
        #try:
            db = AppHelper.get_db()

            if not AppHelper.has_permission("bulk_import_did", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            query = """
            SELECT p.id, p.user_id, p.title, p.content, p.file_name, p.file_data, p.is_active, u.username 
            FROM rc_promotional p
            LEFT JOIN rc_users u ON p.user_id = u.id;
            """
            files = db.fetch_query(query)
            
            file_list = [
            {
                'id': file[0],
                'user_id': file[1],
                'title': file[2],
                'content': file[3],
                'file_name': file[4],
                #'uploaded_at': file[5],
                'file_data': f"data:image/png;base64,{base64.b64encode(file[5]).decode('utf-8')}",
                'is_active': file[6],
                'username': file[7]
            }
            for file in files
            ]
            return {'status': 200, 'data': file_list}

        #except Exception as e:
            #print(f"Failed to get files. Error: {str(e)}")
            #return AppHelper.add_status_code({"status": 400, "message": "Failed to get files"})

    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("bulk_import_did", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        data = request.form
        
        user_id_str = data.get('user_id')  # Example: "5,6,7"
        title = data.get('title')
        content = data.get('content')

        if not user_id_str:
            return AppHelper.add_status_code({"status": 400, "message": "User ID is required"})

        # Convert user_id string to a list of valid IDs
        user_ids = [uid.strip() for uid in user_id_str.split(',') if uid.strip().isdigit()]
        
        if not user_ids:
            return AppHelper.add_status_code({"status": 400, "message": "Invalid user IDs"})

        if 'files' not in request.files:
            return AppHelper.add_status_code({"status": 400, "message": "No file uploaded"})

        # Get list of files
        files = request.files.getlist('files')

        user_uploaded_files = []

        for file in files:
            if file and file.filename:  # Ensure a file is uploaded
                filename = secure_filename(file.filename)
                file_data = file.read()  # Read file binary data only ONCE
                
                for uid in user_ids:
                    query = """
                    INSERT INTO rc_promotional (user_id, title, content, file_name, file_data, uploaded_at, is_active) 
                    VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s) RETURNING id;
                    """
                    params = (uid, title, content, filename, psycopg2.Binary(file_data), 0)
                    result = db.execute_query(query, params)

                    logwrite(f"Inserted for User ID: {uid}, File: {filename}, Result: {result}")

                    user_uploaded_files.append({
                        'user_id': uid,
                        'title': title,
                        'content': content,
                        'file_name': filename,
                        'uploaded_at': datetime.now(timezone.utc).isoformat()
                    })

        return AppHelper.add_status_code({
            "status": 200,
            "message": "Files uploaded and stored in the database successfully",
            "promotional_details": user_uploaded_files
        })




class UserPromotionalResource(Resource):
    @jwt_required()
    def get(self):
        #try:
            db = AppHelper.get_db()

            if not AppHelper.has_permission("forgot_password", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            user_id = get_jwt_identity()

            query = """
            SELECT p.id, p.user_id, p.title, p.content, p.file_name, p.file_data, p.is_active, u.username 
            FROM rc_promotional p
            LEFT JOIN rc_users u ON p.user_id = u.id 
            WHERE p.user_id = %s;
            """
            files = db.fetch_query(query, (user_id,))
            
            file_list = [
            {
                'id': file[0],
                'user_id': file[1],
                'title': file[2],
                'content': file[3],
                'file_name': file[4],
                #'uploaded_at': file[5],
                'file_data': f"data:image/png;base64,{base64.b64encode(file[5]).decode('utf-8')}",
                'is_active': file[6],
                'username': file[7]
            }
            for file in files
            ]
            return {'status': 200, 'data': file_list}

        #except Exception as e:
            #print(f"Failed to get files. Error: {str(e)}")
            #return AppHelper.add_status_code({"status": 400, "message": "Failed to get files"})