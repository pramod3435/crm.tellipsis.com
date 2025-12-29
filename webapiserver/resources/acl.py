from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import requests

#api.add_resource(AddressControlList, '/acl_iplist')
class AddressControlList(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()

            user_id = get_jwt_identity() 
            query = "SELECT * FROM address"
            acl_data = db.fetch_query(query)

            if isinstance(acl_data, bool):
                # Handle error or empty result set
                return {"message": "Failed to fetch ACL list. Error or empty result set"}, 404

            # Convert acl_data to list of dictionaries
            address_list = [{
                "id": row[0],
                "grp": row[1],
                "ip_addr": row[2],
                "mask": row[3],
                "port": row[4],
                "tag": row[5]
            } for row in acl_data]

            return AppHelper.add_status_code({"status":200,"data":address_list})

        except Exception as e:
            return {"message": f"Failed to fetch ACL list. Error: {str(e)}"}, 500

    @jwt_required()
    def post(self):
        try:
            # 'address' is the name of our table in the database
            logwrite(f"ACL calling POST method")
            db      = AppHelper.get_db()
            data    = request.get_json()
            user_id = get_jwt_identity() 
            logwrite(f"ACL Add user_id  : {user_id}")
            # Extract data from JSON payload
            grp     = data.get('grp')
            ip_addr = data.get('ip_addr')
            mask    = data.get('mask')
            port    = data.get('port')
            tag     = data.get('tag')
            logwrite(f"ACL Add ip_addr  : {ip_addr}")
            
            # Replace empty strings with None for integer fields
            if mask == '':
                mask = None
            if port == '':
                port = None
                
            # Validate required fields
            if not all([grp, ip_addr]):
                return {"message": "Missing mandatory fields ( Group or IP address )"}, 400
            logwrite(f"ACL Add going gooodddd  : {grp}")
            query = f"SELECT count(id) FROM address WHERE ip_addr='{ip_addr}'"
            response = db.fetch_query(query)
            if response[0][0] > 0:
                return {"message": "IP address duplicated "}, 400
            # Construct the insert query
            insert_query = "INSERT INTO address (grp, ip_addr"
            values = [grp, ip_addr]

            # Optional fields
            if mask is not None:
                insert_query += ", mask"
                values.append(mask)
            if port is not None:
                insert_query += ", port"
                values.append(port)
            if tag is not None:
                insert_query += ", tag"
                values.append(tag)

            insert_query += ") VALUES (" + ', '.join(['%s'] * len(values)) + ")"
            
            # Execute the insert query
            logwrite(f"ACL Add query is : {insert_query}")
            res = db.execute_query(insert_query, values)
            if res: 
               #call external API here
               response = AppHelper.kam_address_reload()
               logwrite(f"acl address reload {response}")
               #api_res = AppHelper.execute_ban_unban_api(grp,ip_addr)
               if grp == 4: 
                  query = f"""INSERT INTO acl_history(ip,action,description) 
                             VALUES('{ip_addr}','Banned','IP Banned for SIP Communication')"""
                 
                  logwrite(query)
                  db.execute_query(query)
               return AppHelper.add_status_code({"status": 200, "message": "ACL added successfully"})
            else:
               return AppHelper.add_status_code({"status": 300, "message": "Query Failure"})
        except Exception as e:
            logwrite(f"Failed to add ACL. Error: {str(e)}")
            return {"message": f"Failed to add ACL. Error: {str(e)}"}, 500


    @jwt_required()
    def delete(self):
        try:
            # Assuming 'address' is the name of your table in the database
            data = request.get_json()

            if 'id' not in data:
                return {"message": "Record id field is missing"}, 400

            db = AppHelper.get_db()
            query = f"SELECT grp,ip_addr FROM address WHERE id={data['id']}" 
            response = db.fetch_query(query)
            grp,ip_addr = response[0]
            # Construct the delete query
            delete_query = f"DELETE FROM address WHERE id={data['id']}"
            response =  db.execute_query(delete_query)

            # Execute the delete query
            if response:
               if grp == 4:
                  query = f"""INSERT INTO acl_history(ip,action,description) 
                             VALUES('{ip_addr}','UnBanned','IP UnBanned for SIP Communication')"""
                  db.execute_query(query)
                  
               #api_res = AppHelper.execute_ban_unban_api(3,ip_addr)
               response = AppHelper.kam_address_reload()
               return AppHelper.add_status_code({"status": 200, "message": "ACL deleted successfully"})
            else:
               return AppHelper.add_status_code({"status": 300, "message": "ACL deletion Failed"})
        except Exception as e:
            return {"message": f"Failed to delete ACL. Error: {str(e)}"}, 500
