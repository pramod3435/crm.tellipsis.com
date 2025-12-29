from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
import sys
sys.path.append('/usr/local/src/ringoncore/')   # TODO
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import psutil
import random

#from libs.permissions_manager import PermissionsManager
#api.add_resource(PermissionsManager, '/permissions', '/permissions/<int:permission_id>')
class PermissionsManager(Resource):
    @jwt_required()
    def get(self, permission_id=None, role_id=None):
        try:
            logwrite(f"inside get PermissionsManager ") 
            db = AppHelper.get_db()
            if permission_id:
                #db.fetch_query("SELECT id, name, description FROM rc_permissions WHERE id = %s", (permission_id,))

                query = "SELECT * FROM rc_permissions"
                query += f" WHERE id = {permission_id}"
                logwrite(f"get this  Permissions Data: {query}")
                permissions = db.fetch_query(query)
                logwrite(f"Access  Permissions Data: {permissions}")
                #permission = db.cursor.fetchone()
                #logwrite(f"   Permission Data: {permission}")
                db.close_connection()
                if permissions:               
                    res = [{'id': item[0],'permission':item[1],'description':item[2] } for item in permissions]
                    return AppHelper.add_status_code({"status":200,"data":res})
             
                    #return {"status": 200, "data": {"id": permissions[0], "name": permissions[1], "description": permissions[2]}}
                else:
                    return {"status": 404, "message": "Permission item not found"}
            elif role_id: # gives all permissions available for that role i.e User 
                #permissions = db.fetch_query("SELECT id, name, description FROM rc_permissions")
                #user_permissions = db.fetch_query("SELECT permission_id FROM rc_roles_permissions WHERE role_id = %s", (role_id,))
                #permissions = db.cursor.fetchall()
                permissions = db.fetch_query("SELECT id, name, description FROM rc_permissions")
                #permissions = db.cursor.fetchall()
                logwrite(f"Role_id's permissions Data: {permissions}")
                
                permission_list = []
                for perm in permissions:
                    enabled_flag = False
                    #check_exist = db.fetch_query("SELECT * FROM rc_roles_permissions WHERE role_id = %d", (role_id,))
                    query = "SELECT * FROM rc_roles_permissions"
                    query += f" WHERE role_id = {role_id} and permission_id = {perm[0]}"
                    #logwrite(f"check query : {query}")
                    check_exist = db.fetch_query(query)
                    #logwrite(f"check_existcheck_exist : {check_exist}")
                    if len(check_exist) > 0:
                        enabled_flag = True
                    permission = {
                        "id": perm[0],
                        "name": perm[1],
                        "description": perm[2],
                        "enabled": enabled_flag
                    }
                    permission_list.append(permission)

                db.close_connection()
                return {"status": 200, "data": permission_list}

            else:
                permissions = db.fetch_query("SELECT id, name, description FROM rc_permissions")
                #permissions = db.cursor.fetchall()
                logwrite(f"ALL..  Permissions Data: {permissions}")
                permission_list = [{
                    "id": perm[0],
                    "name": perm[1],
                    "description": perm[2]
                } for perm in permissions]
                db.close_connection()
                return {"status": 200, "data": permission_list}
        except Exception as e:
            return {"status": 400, "message": f"Failed to fetch permission item(s). Error: {str(e)}"}

    @jwt_required()
    def put(self):
        try:
            logwrite(f"inside PUT of PermissionsManager ") 
            db = AppHelper.get_db()
            logwrite(f"put got db  : {db}")
            data = request.get_json()
            name        = data['data']['name']
            description = data['data']['description']
            grp_role_id = data['data']['grp_role_id']
            perm_id     = data['data']['perm_id']
            enable_flag = data['data']['enable_flag']

            if enable_flag == True or enable_flag == 1:
                #insert group role id in table
                #query_values = (grp_role_id, perm_id)
                #query = "INSERT INTO rc_roles_permissions (grp_role_id , perm_id)"
                #query += f" values(%s, %s)  ON CONFLICT (role_id, permission_id) DO NOTHING"
                query=f"""INSERT INTO rc_roles_permissions(role_id,permission_id)
                      VALUES ('{grp_role_id}','{perm_id}' )
                      ON CONFLICT (role_id, permission_id) DO NOTHING
                   """
                logwrite(f"Enabling sec perm query: {query}")
                resp = db.execute_query(query)
                logwrite(f"Enabling sec perm result: {resp}")
            else:
                #remove row with that grp id and perm id
                query = "DELETE FROM rc_roles_permissions"
                query += f" WHERE role_id = {grp_role_id} and permission_id = {perm_id}"
                logwrite(f"Disabling sec perm query: {query}")
                resp = db.execute_query(query)
                logwrite(f"Insert sec perm result: {resp}")
            db.close_connection()
            return AppHelper.add_status_code({"status": 200, "message": "User updated successfully"})
        except Exception as e:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "errrrrrr"})

    @jwt_required()
    def post(self):
        try:
            logwrite(f"inside post of PermissionsManager ") 
            db = AppHelper.get_db()
            data = json.loads(request.data)
            name = data.get('name')
            description = data.get('description')
            db.execute_query("INSERT INTO rc_permissions (name, description) VALUES (%s, %s) RETURNING id, name, description", (name, description))
            permission = db.cursor.fetchone()
            db.commit()
            db.close_connection()
            return {"status": 201, "data": {"id": permission[0], "name": permission[1], "description": permission[2]}}
        except Exception as e:
            return {"status": 400, "message": f"Failed to create permission item. Error: {str(e)}"}

    @jwt_required()
    def delete(self, permission_id):
        try:
            db = AppHelper.get_db()
            db.execute_query("DELETE FROM rc_permissions WHERE id = %s", (permission_id,))
            db.commit()
            db.close_connection()
            if cur.rowcount > 0:
                return {"status": 204}
            else:
                return {"status": 404, "message": "Permission not found"}
        except Exception as e:
            return {"status": 400, "message": f"Failed to delete permission item. Error: {str(e)}"}

