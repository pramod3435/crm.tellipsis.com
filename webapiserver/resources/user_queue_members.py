from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class UserQueueMemberResource(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_qmember",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity()
        conditions = [f"user_id={user_id}"]
        name = request.args.get('name')
        query = """SELECT user_id,uniqueid,queue_name,membername,rc_users.username
                   FROM queue_members JOIN rc_users ON rc_users.id=user_id"""
        if name: #get the particular queue details
           conditions.append(f"queue_name={name}")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query = query + " ORDER BY queue_name"
        queues = db.fetch_query(query)
        res = [{'user_id': queue[0],'id': queue[1],'queue': queue[2],'extension':queue[3],'username':queue[4]} for queue in queues]
        return AppHelper.add_status_code({"status":200,"data":res})

    @jwt_required()
    def post(self): 
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_user_qmember", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

            data = request.get_json()

            if 'queue' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "queue field is missing"})

            if 'extensions' not in data or not isinstance(data['extensions'],list):
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "extensions field is missing or not an array"})
               
            added_extensions = []
            user_id = get_jwt_identity()
            extensions = data['extensions']
            queue = data['queue']

            query_select = f"""SELECT COUNT(*) FROM queues 
                               WHERE name = '{queue}' AND user_id = '{user_id}'"""
            result = db.fetch_query(query_select)
            if result[0][0] < 1:
               return AppHelper.add_status_code({"status": 200,"message": f"{queue} queue doest not exist for the user {user_id}"})

            for extension in extensions: 

                query_select = f"""SELECT COUNT(*) FROM subscriber 
                                   WHERE username = '{extension}' AND user_id= '{user_id}'"""
                result = db.fetch_query(query_select)
                if result[0][0] < 1: #checking that user is having this extension
                    continue

                interface = f"Local/{extension}@Queue-Dial"
                query_select = f"""SELECT COUNT(*) FROM queue_members 
                                   WHERE queue_name = '{queue}' AND interface = '{interface}'"""
                result = db.fetch_query(query_select)
                if result[0][0] > 0:
                   continue

                state_interface = f"Custom:{extension}"

                query = f"""INSERT INTO queue_members (user_id,queue_name, membername, interface,state_interface) 
                              VALUES ('{user_id}','{queue}', '{extension}', '{interface}','{state_interface}')"""
                if db.execute_query(query):
                      added_extensions.append(extension)

            db.close_connection()
            return AppHelper.add_status_code({"status": 200,"message": f"{added_extensions} Added Successfully."})

        except Exception as e:
            logwrite(f"Failed to create extensions. Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to Add Queue Member"})

    @jwt_required()
    def delete(self): #Delete a user queue member
        try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("delete_user_qmember",db):
              db.close_connection()
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           data = request.get_json()
               
           update_query = "DELETE FROM queue_members "
           update_values = []
    
           if 'id' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})
           id = data["id"]
           update_query += f" WHERE uniqueid={id}"
           if db.execute_query(update_query):
              return AppHelper.add_status_code({"status": 200, "message": "member deleted successfully"})
           else:
              return AppHelper.add_status_code({"status": 300, "message": "member deletion Failed"})
        except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
