from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from itertools import chain


class UserMohResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_moh", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        name = request.args.get('name')
        user_id = get_jwt_identity()
        conditions = []
        conditions.append(f"moh.user_id = {user_id}")
        query = """
            SELECT moh.name,
                   moh.user_id,
                   ARRAY_AGG(SUBSTRING(mhe.entry FROM '[^/]+$')),
                   rc_users.username
            FROM musiconhold AS moh
            LEFT JOIN musiconhold_entry AS mhe ON moh.name = mhe.name
            JOIN rc_users ON moh.user_id=rc_users.id
        """
        if name:
            conditions.append(f"moh.name = '{name}'")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " GROUP BY moh.name, moh.user_id,rc_users.username ORDER BY moh.name"
        
        moh = db.fetch_query(query)
        res = [{'name': item[0], 'user_id': item[1], 'playlist_entries': item[2],'username':item[3]} for item in moh]
        response = {"status": 200, "data": res}
        db.close_connection()
        return AppHelper.add_status_code(response)
    
    @jwt_required()
    def post(self): 
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_user_moh", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

            data = request.get_json()

            if 'name' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "name field is missing"})

            if 'recordings' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "recordings array field is missing"})

            user_id = get_jwt_identity()
            name = data['name']
            recordings = data['recordings']
            if not isinstance(recordings,list):
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "recordings array field is missing"})

            moh_name = f"{name}_{user_id}"
            #Check if the queuename is already exists
            query = f"SELECT COUNT(*) FROM musiconhold WHERE name = '{moh_name}'"
            result = db.fetch_query(query)
            logwrite(f"result value: {result}")
            if result[0][0] > 0:
                db.close_connection()
                return AppHelper.add_status_code({"status":400, "message": f"moh Already Exists with the name {data['name']} for this user"})

            query = f"""INSERT INTO musiconhold(name,user_id,mode) 
                          VALUES ('{moh_name}','{user_id}','playlist')"""
            resp = db.execute_query(query)
            for index,record_id in enumerate(recordings):
                query = f"SELECT file_path FROM rc_recordings WHERE id={record_id}" 
                result = db.fetch_query(query)
                if not result:
                   continue
                file_path = result[0][0]
                file_path_no_ext = file_path[:-4]  # remove .wav
                
                position = 1 + index
                query = f"INSERT INTO musiconhold_entry(name,position,entry) VALUES('{moh_name}','{position}','{file_path_no_ext}')"
                db.execute_query(query)
            db.close_connection()
            if(resp):
              return AppHelper.add_status_code({"status": 200, "message": "Moh Created Successfully."})
            else:
              return AppHelper.add_status_code({"status": 200, "message": "Moh Creation Failed"})
        except Exception as e:
            logwrite(f"Failed to create moh Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to create moh"})

    @jwt_required()
    def put(self): 
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("update_user_moh", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

            data = request.get_json()

            if 'name' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "name field is missing"})

            if 'recordings' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "recordings array field is missing"})

            moh_name = data['name']
            recordings = data['recordings']
            if not isinstance(recordings,list):
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "recordings array field is missing"})
            
            query = f"DELETE FROM musiconhold_entry WHERE name='{moh_name}'"
            db.execute_query(query)
            
            for index,record_id in enumerate(recordings):
                query = f"SELECT file_path FROM rc_recordings WHERE id={record_id}" 
                result = db.fetch_query(query)
                if not result:
                   continue
                file_path = result[0][0]
                file_path_no_ext = file_path[:-4]  # remove .wav
                position = 1 + index
                query = f"INSERT INTO musiconhold_entry(name,position,entry) VALUES('{moh_name}','{position}','{file_path_no_ext}')"
                db.execute_query(query)
            return AppHelper.add_status_code({"status": 200, "message": "Moh updated Successfully."})
        except Exception as e:
            logwrite(f"Failed to create moh Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to update moh"})

class GetUserProfileRecordings(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_recording",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity()
        if not user_id:
           return AppHelper.add_status_code({"status":403,"message":"user id field is missing"})
        query = f"SELECT id,name FROM rc_recordings WHERE user_id={user_id}"
        records = db.fetch_query(query)
        return AppHelper.add_status_code({"status": 200, "data": records})

class GetUserProfileMoh(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_moh",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity()
        if not user_id:
           return AppHelper.add_status_code({"status":403,"message":"user id field is missing"})
        query = f"SELECT name FROM musiconhold WHERE user_id={user_id}"
        records = db.fetch_query(query)
        record_list = list(chain(*records))
        return AppHelper.add_status_code({"status": 200, "data": record_list})


