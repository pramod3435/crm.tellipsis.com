from flask import Flask, request, jsonify,Response,send_file
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import os
from dotenv import load_dotenv
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'wav'}

class RecordingResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_recording", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        conditions = []
        params = []
        query = """
            SELECT
                rcr.id,
                rcr.name,
                rc_users.username,
                rcr.file_path,
                rcr.created_date,
                rcr.updated_date
            FROM
                rc_recordings rcr
            JOIN
                rc_users ON rcr.user_id = rc_users.id
            """

        if AppHelper.is_reseller(db):
            uid = get_jwt_identity() 
            reseller_users = db.fetch_query("SELECT id FROM rc_users where  reseller_id= %s", (uid,))
            ids = tuple(user[0] for user in reseller_users)
            conditions.append("rc_users.id IN %s")
            params.append(ids)
            logwrite(f"31 query : {query}")

        if conditions:
           query += " WHERE " + " AND ".join(conditions) 
        query += " ORDER BY rcr.id DESC"      
        records = db.fetch_query(query, params)
        res = []
        if records:
            res = [{'id':record[0],'name': record[1],'username':record[2],'file': os.path.basename(record[3]),
                    'created_date': record[4],'updated_date':record[5] } for record in records]
        return AppHelper.add_status_code({"status": 200, "data": res})
    
    @jwt_required()
    def post(self): 
        db = AppHelper.get_db()
        if not AppHelper.has_permission("create_recording", db):
            return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.form
        if 'name' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "name field is missing"})

        if 'user_id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "user_id field is missing"})

        if data['name'] == "" or AppHelper.contains_empty_spaces(data['name']):
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "name field contains spaces"})

        name = data['name']
        user_id = data['user_id']

        query = f"SELECT count(*) FROM rc_recordings WHERE name='{name}' and user_id={user_id}"
        resp = db.fetch_query(query)
        if resp[0][0] > 0:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Name for this user duplicated"})

        file = request.files.get('file')
        if not file:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "File is missing"})

        file_extension=file.filename.rsplit('.', 1)[1]; 
        # Check if the file has an allowed extension
        if '.' not in file.filename or file_extension not in ALLOWED_EXTENSIONS:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Invalid file extension"})

        filename = secure_filename(file.filename)

        # Secure the filename to prevent any security issues
        filename = secure_filename(name) #save the file in the same recording name although it file name is different

        # Construct the file path
        upload_folder = os.getenv('RECORDING_PATH')
        upload_folder_user_id = upload_folder + user_id + '/';
        os.makedirs(upload_folder_user_id, exist_ok=True)
        filepath = os.path.join(upload_folder_user_id,filename+"."+file_extension)

        # Check if the file already exists
        if os.path.exists(filepath):
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "File already exists"})

        # Save the file to the preconfigured location
        file.save(filepath)

        AppHelper.sync_recording_files() 

        # Insert file information into the database
        query = "INSERT INTO rc_recordings (user_id,name, file_path) VALUES (%s, %s,%s)"
        params = (user_id,name,filepath)
        if(db.execute_query(query, params)):
           return AppHelper.add_status_code({"status": 200, "message": "File uploaded successfully"})
        else:
           return AppHelper.add_status_code({"status": 200, "message": "File uploaded failed"})

    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("update_recording", db):
            return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})
    
        data = request.form
        if 'id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "ID field is missing"})
    
        rec_id = data['id']
    
        # Check if the recording with the given ID exists
        query = f"SELECT file_path FROM rc_recordings WHERE id={rec_id}"
        existing_recording = db.fetch_query(query)
        if not existing_recording:
            db.close_connection()
            return AppHelper.add_status_code({"status": 404, "message": "Announcement not found"})
    
        file = request.files.get('file')
        if not file:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "File is missing"})
    
        file_extension=file.filename.rsplit('.', 1)[1]; 
        # Check if the file has an allowed extension
        if '.' not in file.filename or file_extension not in ALLOWED_EXTENSIONS:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Invalid file extension"})
    
        # Save the file to the preconfigured location
        filepath = existing_recording[0][0];
        res = file.save(filepath)
        AppHelper.sync_recording_files() 
        return AppHelper.add_status_code({"status": 200, "message": "File replaced successfully"})

class GetRecording(Resource):
    @jwt_required()
    def get(self,file_id): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("play_admin_recording",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        if not file_id:
           return AppHelper.add_status_code({"status":403,"message":"File id is missing"})
        query = f"SELECT file_path FROM rc_recordings WHERE id={file_id}"
        records = db.fetch_query(query)
        if records:
           file_path = records[0][0]
           return send_file(file_path)
        return AppHelper.add_status_code({"status": 400, "data": "File not found"})


