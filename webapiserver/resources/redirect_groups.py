from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class RedirectGroups(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            where = ""
            user_id = request.args.get('user_id')
            if user_id:
               where = f"WHERE rcg.user_id={user_id}"
            
            query = f"""SELECT rcg.id,rcg.group_name,rcg.user_id,ru.username,rcg.description,rcg.call_threading
                       FROM rc_redirect_groups rcg LEFT JOIN rc_users ru ON rcg.user_id = ru.id
                       {where}
                       ORDER BY rcg.user_id"""
            
            groups = db.fetch_query(query)
            if not groups:
                return AppHelper.add_status_code({"status": 404, "message": "No redirect groups found"})

            result = [
                {
                    "id": group[0],
                    "group_name": group[1],
                    "user_id": group[2],
                    "user_name": group[3],
                    "description": group[4],
                    "call_threading": group[5]
                }
                for group in groups
            ]
            return AppHelper.add_status_code({"status":200,"data":result})
        finally:
            db.close_connection()

    @jwt_required()
    def post(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            group_name = data.get('group_name')
            user_id = data.get('user_id')
            description = data.get('description')
            call_threading = data.get('call_threading')
            if not description:
                description = ''

            if not group_name:
                return AppHelper.add_status_code({"status": 400, "message": "group_name is required"})

            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "user_id is required"})

            # Check if the IP address already exists
            query = f"SELECT count(id) FROM rc_redirect_groups WHERE  group_name = '{group_name}' AND user_id={user_id}"
            response = db.fetch_query(query)
            if response[0][0] > 0:
                return AppHelper.add_status_code({"status": 403, "message": "Group already exist for the user_id"})

            # Insert new redirect group
            query = f"""INSERT INTO rc_redirect_groups (group_name, user_id,description,call_threading) 
                        VALUES ('{group_name}',{user_id},'{description}','{call_threading}') RETURNING id"""
            result = db.execute_query(query)
            
            group_id = db.cursor.fetchone()[0]
            return AppHelper.add_status_code({"status": 201, "group_id": group_id})
           
        except Exception as e:
           logwrite(f"Failed to create redirect groups Error: {str(e)}")
           return AppHelper.add_status_code({"status": 400, "message": "Failed to create redirect groups"})
        finally:
            db.close_connection()

    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("update_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json

            group_id = data.get('id')
            if not group_id:
                return AppHelper.add_status_code({"status": 400, "message": "id  is required"})

            group_name = data.get('group_name')
            if not group_name:
                return AppHelper.add_status_code({"status": 400, "message": "group_name is required"})

            user_id = data.get('user_id')
            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "user_id is required"})

            description = data.get('description')
            if not description:
                   description = ''

            call_threading = data.get('call_threading')

            query = f"""SELECT count(id) FROM rc_redirect_groups 
                        WHERE user_id={user_id} AND group_name = '{group_name}' AND id != {group_id}"""

            response = db.fetch_query(query)
            if response[0][0] > 0:
                return AppHelper.add_status_code({"status": 403, "message": "Group name already exist for the user_id"})
             
            # Update existing redirect group
            query = f"""UPDATE rc_redirect_groups SET group_name = '{group_name}',description = '{description}',call_threading = {call_threading}
                        WHERE id = {group_id} AND user_id = {user_id}"""
            resp = db.execute_query(query)
            
            if db.cursor.rowcount == 0:
                return AppHelper.add_status_code({"status": 404, "message": "Redirect group not found or no changes made"})

            return AppHelper.add_status_code({"status": 200, "message": "Redirect group name updated successfully"})
        except Exception as e:
            logwrite(f"Failed to update redirect groups Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to update redirect groups"})
        finally:
            db.close_connection()

    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("delete_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            # Ensure the 'id' field is present
            if 'id' not in data:
                return AppHelper.add_status_code({"status": 400, "message": "ID field is missing"})

            detail_id = data['id']

            # Check if the record exists before attempting to delete
            query = "SELECT COUNT(*) FROM rc_redirect_groups WHERE id = %s"
            if db.fetch_query(query, (detail_id,))[0][0] == 0:
                return AppHelper.add_status_code({"status": 404, "message": "Detail not found"})

            # Delete the record
            delete_query = "DELETE FROM rc_redirect_groups WHERE id = %s"
            db.execute_query(delete_query, (detail_id,))

            #delete rc_redirect_groups detail
            delete_query = "DELETE FROM rc_redirect_group_details WHERE redirect_group_id = %s"
            db.execute_query(delete_query, (detail_id,))
            return AppHelper.add_status_code({"status": 200, "message": "Detail deleted successfully"})
        except Exception as e:
            logwrite(f"Failed to delete detail. Error: {str(e)}")
        finally:
            db.close_connection()

class GetUserRedirectGroups(Resource):
    @jwt_required()
    def get(self): #Fetch users DIDes
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_redirect_group",db):
            db.close_connection()
            return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity()
        if not user_id or user_id == "":
                return AppHelper.add_status_code({"status":400, "message": "user_id argument missing"})

        query = f"""SELECT id,group_name,description,user_id,call_threading 
                    FROM rc_redirect_groups
                    WHERE user_id={user_id}"""
        query = query + " ORDER BY id"
        redirectgroups = db.fetch_query(query,None,True)
        return AppHelper.add_status_code({"status":200,"data":redirectgroups})
      
    @jwt_required()
    def post(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_user_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            group_name = data.get('group_name')
            user_id = get_jwt_identity()
            description = data.get('description')
            call_threading = data.get('call_threading')
            if not description:
                description = ''

            if not group_name:
                return AppHelper.add_status_code({"status": 400, "message": "group_name is required"})

            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "user_id is required"})

            # Check if the IP address already exists
            query = f"SELECT count(id) FROM rc_redirect_groups WHERE  group_name = '{group_name}' AND user_id={user_id}"
            response = db.fetch_query(query)
            if response[0][0] > 0:
                return AppHelper.add_status_code({"status": 403, "message": "Group already exist for the user_id"})

            # Insert new redirect group
            query = f"""INSERT INTO rc_redirect_groups (group_name, user_id,description,call_threading) 
                        VALUES ('{group_name}',{user_id},'{description}','{call_threading}') RETURNING id"""
            result = db.execute_query(query)
            group_id = db.cursor.fetchone()[0]

            return AppHelper.add_status_code({"status": 201, "group_id": group_id})
        except Exception as e:
            logwrite(f"Failed to create redirect groups Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to create redirect groups"})
        finally:
            db.close_connection()

    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("update_user_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json

            group_id = data.get('id')
            call_threading = data.get('call_threading')
            if not group_id:
                return AppHelper.add_status_code({"status": 400, "message": "id  is required"})

            group_name = data.get('group_name')
            if not group_name:
                return AppHelper.add_status_code({"status": 400, "message": "group_name is required"})

            user_id = get_jwt_identity()
            if not user_id:
                return AppHelper.add_status_code({"status": 400, "message": "user_id is required"})

            description = data.get('description')
            if not description:
                   description = ''

            query = f"""SELECT count(id) FROM rc_redirect_groups 
                        WHERE user_id={user_id} AND group_name = '{group_name}' AND id != {group_id}"""

            response = db.fetch_query(query)
            if response[0][0] > 0:
                return AppHelper.add_status_code({"status": 403, "message": "Group name already exist for the user_id"})
             
            # Update existing redirect group
            query = f"""UPDATE rc_redirect_groups SET group_name = '{group_name}',description = '{description}',call_threading = {call_threading}
                        WHERE id = {group_id} AND user_id = {user_id}"""
            resp = db.execute_query(query)

            if db.cursor.rowcount == 0:
                return AppHelper.add_status_code({"status": 404, "message": "Redirect group not found or no changes made"})

            return AppHelper.add_status_code({"status": 200, "message": "Redirect group name updated successfully"})
        except Exception as e:
            logwrite(f"Failed to update redirect groups Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to update redirect groups"})
        finally:
            db.close_connection()

    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        try:
            # Check if the user has the appropriate permission
            if not AppHelper.has_permission("delete_user_redirect_group", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()

            # Ensure 'id' field is present
            if 'id' not in data:
                return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

            detail_ids = data['id']
            user_id = get_jwt_identity()

            # Convert to list if a single value is provided
            if isinstance(detail_ids, int):
                detail_ids = [detail_ids]
            elif not isinstance(detail_ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "Invalid id format, must be an integer or list"})

            # Check if records exist and belong to the user
            placeholders = ','.join(['%s'] * len(detail_ids))
            query = f"SELECT COUNT(*) FROM rc_redirect_groups WHERE id IN ({placeholders}) AND user_id = %s"
            params = detail_ids + [user_id]

            if db.fetch_query(query, params)[0][0] == 0:
                return AppHelper.add_status_code({"status": 404, "message": "Details not found or User not authorized"})

            # If records exist, proceed to delete
            delete_query = f"DELETE FROM rc_redirect_groups WHERE id IN ({placeholders}) AND user_id = %s"
            db.execute_query(delete_query, params)
            
            # Delete related records in rc_redirect_group_details
            delete_details_query = f"DELETE FROM rc_redirect_group_details WHERE redirect_group_id IN ({placeholders})"
            db.execute_query(delete_details_query, detail_ids)

            return AppHelper.add_status_code({"status": 200, "message": "Details deleted successfully"})
        
        except Exception as e:
            logwrite(f"Failed to delete details. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal server error"})
        
        finally:
            db.close_connection()



