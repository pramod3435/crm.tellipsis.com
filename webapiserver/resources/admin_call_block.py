from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import reqparse,Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import psutil
import random

# sample table
"""
CREATE TABLE public.rc_callerid_block (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    type varchar,
    details varchar,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT true
);

"""

class AdminCallBlock(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_calleridblock",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        record_id = request.args.get('id')
        query = f"""SELECT rcb.id,rc_users.username,rcb.type,rcb.details,rcb.description,rcb.is_active
                   FROM rc_callerid_block rcb
                   LEFT JOIN rc_users ON rcb.user_id=rc_users.id
                   """
        if record_id: #get the particular record details
           query = query + f" AND rcb.id={record_id}"
           logwrite(query)
        records = db.fetch_query(query)
        res = [{'id': record[0],'username':record[1],'type':record[2],'details':record[3],'description':record[4],'is_active':record[5]} for record in records]
        return AppHelper.add_status_code({"status":200,"data":res})

    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("create_calleridblock",db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        #user_id = get_jwt_identity()

        if 'user_id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "user_id field is missing"})
        
        if 'details' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "number to block field is missing"})

        if 'type' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "type field is missing"})

        if data['type'] not in ["CallerID", "AreaCode"]:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Unknown type"})

        description = None
        if data['description']:
           description = data['description']
   
        # Check the duplication entry
        query = f"SELECT COUNT(*) FROM rc_callerid_block WHERE details = '{data['details']}' AND type='{data['type']}' AND user_id={data['user_id']}"
        result = db.fetch_query(query)
        if result[0][0] > 0:
            return AppHelper.add_status_code({"status": 400, "message": "number with type already exists"})

        # Insert new caller ID block
        query = """
            INSERT INTO rc_callerid_block (user_id,type,details,description)
            VALUES (%s, %s, %s, %s) RETURNING id
        """
        values = (data['user_id'],data['type'], data['details'],description)
        resp = db.execute_query(query,values)
        if(resp):
          return AppHelper.add_status_code({"status":200,"message":"Callerid block created successfully"})
        else:
          return AppHelper.add_status_code({"status": 400, "message": "Record creation failed"})
 
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("update_calleridblock", db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        #user_id = get_jwt_identity()

        if 'id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

        id = data['id']
        update_query = "UPDATE rc_callerid_block SET "
        update_values = []
        if 'type' in data:
            update_values.append(f"type = '{data['type']}'")    
        if 'details' in data:
            update_values.append(f"details = '{data['details']}'")
        if 'description' in data:
            update_values.append(f"description = '{data['description']}'")
        if 'is_active' in data:
            update_values.append(f"is_active = '{data['is_active']}'")

        if not update_values:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})

        update_query += ', '.join(update_values)
        update_query += f" WHERE id={id}"

        if db.execute_query(update_query):
           return AppHelper.add_status_code({"status": 200, "message": "Updated successfully"})
        else:
              return AppHelper.add_status_code({"status": 300, "message": "Updation Failed"})
        #except Exception as e:
        #    logwrite(f"Failed to update user. Error: {str(e)}")
        #    return AppHelper.add_status_code({"status":400, "message": "Failed to update user"})

    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("delete_calleridblock", db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        #user_id = get_jwt_identity()
        if 'id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

        record_id = data['id']
        query = f"DELETE FROM rc_callerid_block WHERE id={record_id}"
        if db.execute_query(query):
           return AppHelper.add_status_code({"status": 200, "message": "Record Deleted successfully"})
        else:
           return AppHelper.add_status_code({"status": 300, "message": "Record Deletion Failed"})

#Call Block Multiple Active/Deactive
class MultipleCallblock(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_calleridblock", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            logwrite(f"Call Block Acvice Deactive Request Data: {data}")

            ids = data.get('ids')  # expecting a list of IDs
            is_active = data.get('is_active')
            if not ids or not isinstance(ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "ids (array) is required"})

            # Prepare the SQL IN clause
            placeholders = ','.join(str(int(i)) for i in ids)  # Ensure integers
            update_query = f"""
                UPDATE rc_callerid_block 
                SET is_active = {is_active} 
                WHERE id IN ({placeholders})
            """
            logwrite(f"Update Query: {update_query}")
            db.execute_query(update_query)

            return AppHelper.add_status_code({"status": 200, "message": "Active/Deactive successfully"})

        except Exception as e:
            logwrite(f"Failed to acvice/deactive. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})
        
#user Active/Deactive
class MultipleuserCallblock(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_userbilling_history", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
             
            user_id = get_jwt_identity()
            data = request.json
            #logwrite(f"Call Block Acvice Deactive Request Data: {data}")

            ids = data.get('ids')  # expecting a list of IDs
            is_active = data.get('is_active')
            if not ids or not isinstance(ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "ids (array) is required"})

            # Prepare the SQL IN clause
            placeholders = ','.join(str(int(i)) for i in ids)  # Ensure integers
            update_query = f"""
                UPDATE rc_callerid_block 
                SET is_active = {is_active} 
                WHERE id IN ({placeholders}) AND user_id={user_id}
            """
            logwrite(f"User Update Query: {update_query}")
            db.execute_query(update_query)

            return AppHelper.add_status_code({"status": 200, "message": "Active/Deactive successfully"})

        except Exception as e:
            logwrite(f"Failed to acvice/deactive. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})        
