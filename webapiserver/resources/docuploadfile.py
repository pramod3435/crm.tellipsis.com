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

class FileUploadResource(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()

            # Check if the user has permission to list documents
            if not AppHelper.has_permission("list_user_docs", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # Get user_id from request arguments
            user_id = request.args.get('user_id')
            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "User ID is required"})

            # Retrieve files for the authenticated user
            query = "SELECT id, user_id, file_name, file_data FROM rc_user_kyc_files WHERE user_id = %s;"
            params = (user_id,)
            files = db.fetch_query(query, params)

            # Convert file information to a list of dictionaries
            #file_list = [{'id': file[0], 'file_name': file[1], 'file_data': base64.b64encode(file[2]).decode('utf-8')} for file in files]
            
            file_list = [
            {
                'id': file[0],
                'user_id': file[1],
                'file_name': file[2],
                'file_data': f"data:image/png;base64,{base64.b64encode(file[3]).decode('utf-8')}"  # Assuming PNG images
            }
            for file in files
            ]

            return {'status': 200, 'data': file_list}

        except Exception as e:
            print(f"Failed to get files. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to get files"})

    @jwt_required()
    def post(self):
        #try:
            db = AppHelper.get_db()
            # Check if the user has permission to upload documents
            if not AppHelper.has_permission("upload_user_docs", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            # Get user_id from request arguments
            user_id = request.args.get('user_id')
            #user_id = get_jwt_identity()

            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "User ID is required"})

            # Check if files are included in the request
            if 'files' not in request.files:
                return {'message': 'No files part'}, 400

            files = request.files.getlist('files')
            #print(files)
            user_uploaded_files = []

            for file in files:
                # Check if the user submitted an empty part without filename
                if file.filename == '':
                    return {'message': 'No selected file'}, 400

                # Secure the filename to prevent any security issues
                filename = secure_filename(file.filename)

                # Read the file content
                file_data = file.read()

                # Save the file to the database with uploaded_at timestamp
                query = f"""
                INSERT INTO rc_user_kyc_files (user_id, file_name, file_data, uploaded_at) 
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP) RETURNING id;
                """
                params = (user_id, filename, psycopg2.Binary(file_data))
                
                result = db.execute_query(query, params)
                #print(result)
                user_uploaded_files.append({
                  'file_id': user_id,
                  'file_name': filename,
                  'uploaded_at': datetime.now(timezone.utc).isoformat()
                })
            
            return AppHelper.add_status_code({
                "status": 200, 
                "message": "Files uploaded and stored in the database successfully", 
                "user_kyc_files": user_uploaded_files
            })

        #except Exception as e:
            print(f"Failed to upload files. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to upload files"})


    @jwt_required()
    def delete(self):
        try:
            db = AppHelper.get_db()

            # Check if the user has permission to delete
            if not AppHelper.has_permission("update_user_docs", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # Get user_id from request arguments
            user_id = request.args.get('user_id')
            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "User ID is required"})

            # Get file_id from request arguments
            file_id = request.args.get('file_id')
            if not file_id:
                return AppHelper.add_status_code({"status": 400, "message": "file_id is required"})

            # Check if the file belongs to the authenticated user
            query = "SELECT user_id, file_name FROM rc_user_kyc_files WHERE id = %s;"
            params = (file_id,)
            result = db.fetch_query(query, params)

            if not result:
                db.close_connection()
                return AppHelper.add_status_code({"status": 404, "message": "File not found"})

            if result[0][0] != user_id:
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # Delete the file from the database
            query = "DELETE FROM rc_user_kyc_files WHERE id = %s;"
            params = (file_id,)
            db.execute_query(query, params)
            db.commit()

            return {'message': 'File deleted successfully'}, 200

        except Exception as e:
            print(f"Failed to delete file. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to delete file"})

    @jwt_required()
    def put(self):
        try:
            db = AppHelper.get_db()

            # Check if the user has permission to update documents
            if not AppHelper.has_permission("update_user_docs", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # Get user_id from request arguments
            user_id = request.args.get('user_id')
            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "User ID is required"})

            # Check if 'file' is in the request.files
            if 'file' not in request.files:
                return {'message': 'No file part'}, 400

            file = request.files['file']

            # Check if the user submitted an empty part without filename
            if file.filename == '':
                return {'message': 'No selected file'}, 400

            # Secure the filename to prevent any security issues
            filename = secure_filename(file.filename)

            # Read the file content
            file_data = file.read()

            # update the file to the database now
            query = "UPDATE rc_user_kyc_files SET file_name = %s, file_data = %s, uploaded_at = CURRENT_TIMESTAMP WHERE user_id = %s RETURNING id;"
            params = (filename, psycopg2.Binary(file_data), user_id)
            file_id = db.fetch_query(query, params)[0][0]
            db.commit()

            return {'message': 'File updated in the database successfully', 'file_id': file_id, 'uploaded_at': datetime.utcnow()}, 200

        except Exception as e:
            print(f"Failed to update file. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to update file"})
