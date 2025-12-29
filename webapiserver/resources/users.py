from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import random

class UserResource(Resource):

    @jwt_required()
    def post(self): #Create a User
        #try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_user",db):
               return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
            data = request.get_json()

            logwrite(f"user create api: data value: {data}")
            if not "username" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing username mandatory field"})
           
            if not "emailid" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing emailid mandatory field"})

            if not "password" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing password mandatory field"})

            if not "role_id" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing role_id mandatory field"})

            if not "is_active" in data:
                data['is_active'] = 't'

            #address = data.get("address", None)
            
            #Check if the username already exists
            username = data['username']
            emailid = data['emailid']
            query = f"SELECT COUNT(*) FROM rc_users WHERE username = '{username}' or emailid = '{emailid}'"
            result = db.fetch_query(query)
            logwrite(f"result value: {result}")
            if result[0][0] > 0:
                return AppHelper.add_status_code({"status":400, "message": "Username or Emailid Already Exists"}) 

            reseller_id = None 
            if "reseller_id" in data and data['reseller_id'] != '':
                reseller_id = data['reseller_id']
            
            amount = data['amount']

            password = data['password']
            role_id = data['role_id']
            is_active = data['is_active']
            feature_type = data['feature']
            address = data['address']

            query = """
            INSERT INTO rc_users(username, emailid, password, role_id, is_active, address, created_date, reseller_id, amount)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), %s, %s)
            RETURNING id
            """ 

            values = (username,emailid,password,role_id,is_active,address,reseller_id,amount)
            resp = db.execute_query(query,values)
            logwrite(resp)
            user_id = db.cursor.fetchone()[0]
            if user_id:
                # Insert into rc_blocked_features
                for feature in feature_type:
                    query = f"INSERT INTO rc_blocked_features(user_id, feature) VALUES (%s, %s)"
                    db.execute_query(query, (user_id, feature))
                return AppHelper.add_status_code({"status":200, "message": "User created successfully."})
            else:
               return AppHelper.add_status_code({"status":300, "message": "User creation failed"})
        #except Exception as e:
         #   logwrite(f"Failed to create user. Error: {str(e)}") 
          #  return AppHelper.add_status_code({"status":400, "message": "Failed to create user"})
        #finally:
         #   db.close_connection()

    @jwt_required()
    def get(self): #Fetch one record or multiple record
        try:
             db = AppHelper.get_db()
             if not AppHelper.has_permission("list_user",db):
                db.close_connection()
                return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
             
             is_active = request.args.get('is_active')
                
             conditions = [] 

             query = """
                SELECT rc_users.id, rc_users.username, rc_users.emailid, rc_roles.name, rc_users.is_active, rc_users.address, 
                       rc_users.created_date, rc_users.updated_date, rc_users.service_type, rc_users.role_id, 
                       rc_users.extensions_limit, rc_users.reseller_id, rc_users.extension, 
                       rc_users.attempts,rc_users.password,
                       array_agg(DISTINCT rc_blocked_features.feature) AS blocked_features, 
                       rc_users.status_changed_by, rc_users.status_role_id,rc_users.amount,
                       (SELECT COUNT(didnumber) FROM rc_redirect_did WHERE rc_redirect_did.user_id = rc_users.id AND rc_redirect_did.status = TRUE) as did_count
                FROM rc_users 
                JOIN rc_roles ON rc_users.role_id = rc_roles.id
                LEFT JOIN rc_redirect_did ON rc_users.id = rc_redirect_did.user_id
                LEFT JOIN rc_blocked_features ON rc_users.id = rc_blocked_features.user_id
             """    
             if AppHelper.is_reseller(db):
                user_id=get_jwt_identity()
                conditions.append(f"rc_users.reseller_id = '{user_id}'")

             if is_active: 
                conditions.append(f"rc_users.is_active = '{is_active}'")

             if conditions:
                query += " WHERE " + " AND ".join(conditions)

             query += """
                GROUP BY rc_users.id, rc_users.username, rc_users.emailid, rc_roles.name, rc_users.is_active, rc_users.address, 
                         rc_users.created_date, rc_users.updated_date, rc_users.service_type, rc_users.role_id, 
                         rc_users.extensions_limit, rc_users.reseller_id, rc_users.extension, 
                         rc_users.attempts,rc_users.password, 
                         rc_users.status_changed_by, rc_users.status_role_id, rc_users.amount
                ORDER BY rc_users.id
              """   
                
             logwrite(f"GET USER LIST QUERY : {query}")
             users = db.fetch_query(query)
             db.close_connection()
             
             res = [{'id': user[0],'username':user[1],'email':user[2],
                     'role':user[3],'is_active':user[4],'address':user[5],'created_date':user[6],
                     'updated_date':user[7],'service_type':user[8],
                     'role_id':user[9],'extensions_limit':user[10],'reseller_id':user[11],
                     'extension':user[12],'attempts':user[13],
                     'password':user[14], 'feature': user[15], 'status_changed_by': user[16],
                     'status_role_id': user[17], 'amount': user[18], 'did_count': user[19] } for user in users]
             return AppHelper.add_status_code({"status": 200, "data": res})
        except Exception as e:
            logwrite(f"Failed to fetch user(s). Error: {str(e)}") 
            return AppHelper.add_status_code({"status":400, "message": "Failed to Fetch user(s)"})
        finally:
            db.close_connection()

    @jwt_required()
    def put(self): #Update Record
        #try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("update_user",db):
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           status_changed_by = get_jwt_identity()
           username_query = f"SELECT username,role_id FROM rc_users WHERE id={status_changed_by}"
           user_result = db.fetch_query(username_query)
           if user_result:
              username = user_result[0][0]
              role_ids = user_result[0][1]
              logwrite(f"result username value: {role_ids}")
           data = request.get_json()
          
           if 'user_id' not in data:
            return AppHelper.add_status_code({"status": 400, "message": "User id field is missing"})
           user_id = data['user_id']
            # Check for duplicate username
           if 'username' in data:
                  new_username = data['username']
                  username_check_query = f"SELECT COUNT(*) FROM rc_users WHERE username = '{new_username}' AND id != {user_id}"
                  username_check_result = db.fetch_query(username_check_query)
                  if username_check_result[0][0] > 0:
                     return AppHelper.add_status_code({"status": 400, "message": f"Username {new_username} already exists"})
            # Check for duplicate emailid
           if 'emailid' in data:
                  new_emailid = data['emailid']
                  emailid_check_query = f"SELECT COUNT(*) FROM rc_users WHERE emailid = '{new_emailid}' AND id != {user_id}"
                  emailid_check_result = db.fetch_query(emailid_check_query)
                  if emailid_check_result[0][0] > 0:
                     return AppHelper.add_status_code({"status": 400, "message": f"Email ID {new_emailid} already exists"})

           update_query = "UPDATE rc_users SET updated_date = now(), "
           update_values = []

           if 'role_id' in data:
               update_values.append(f"role_id = {data['role_id']}")

           if 'username' in data:
               update_values.append(f"username = '{data['username']}'")

           if 'emailid' in data:
               update_values.append(f"emailid = '{data['emailid']}'")        

           if 'is_active' in data:
               update_values.append(f"is_active = '{data['is_active']}'")
               if data['is_active'] == 'f' or data['is_active'] == 's':
                  update_values.append(f"description = 'Account Suspended by Admin or Reseller'")
               else:  #Enable active request
                  update_values.append("description = ''")
               update_values.append("lock_time = NULL")
               data['attempts'] = 0

           if 'address' in data:
               update_values.append(f"address = '{data['address']}'")
                  

           if 'password' in data:
               update_values.append(f"password = '{data['password']}'")

           if 'reseller_id' in data:
               if data['reseller_id'] == None:
                  update_values.append(f"reseller_id = NULL")
               else:
                  update_values.append(f"reseller_id = '{data['reseller_id']}'")

           if 'amount' in data:
               update_values.append(f"amount = '{data['amount']}'")

           if 'attempts' in data:
               update_values.append(f"attempts = '{data['attempts']}'")
               update_values.append(f"status_changed_by = '{username}'")
               update_values.append(f"status_role_id = '{role_ids}'")
           
           if not update_values:
               return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})

           if 'user_id' not in data:
               return AppHelper.add_status_code({"status": 400, "message": "User id field is missing"})

           user_id = data['user_id']     
           update_query += ', '.join(update_values)
           update_query += f" WHERE id = {user_id}"
           logwrite(f"result value: {update_query}")
           if db.execute_query(update_query):
              delete_query = f"DELETE FROM rc_blocked_features WHERE user_id = {user_id}"
              logwrite(f"delete value: {delete_query}")
              db.execute_query(delete_query)
              if 'feature' in data:
                    for features in data['feature']:
                        insert_query = "INSERT INTO rc_blocked_features(user_id, feature) VALUES (%s, %s)"
                        db.execute_query(insert_query, (user_id, features))
              
              return AppHelper.add_status_code({"status": 200, "message": "User updated successfully"})
           else:
              return AppHelper.add_status_code({"status": 300, "message": "User updation Failed"})
        #except Exception as e:
         #   logwrite(f"Failed to update user. Error: {str(e)}") 
          #  return AppHelper.add_status_code({"status":400, "message": "Failed to update user"})
        #finally:
        #    db.close_connection()



class GetUsersList(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        query = f"SELECT id,username FROM rc_users WHERE role_id=4"
        users = db.fetch_query(query)
        db.close_connection()
        users_dict = {user[0]: user[1] for user in users}
        return AppHelper.add_status_code({"status": 200, "data":users_dict})

class GetResellersList(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        query = f"SELECT id,username FROM rc_users WHERE role_id=3"
        users = db.fetch_query(query)
        db.close_connection()
        users_dict = {user[0]: user[1] for user in users}
        return AppHelper.add_status_code({"status": 200, "data":users_dict})

class GetResellerUsersList(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        reseller_id = request.args.get('reseller_id')
        if not reseller_id:
           reseller_id = get_jwt_identity()
        query = f"SELECT id,username FROM rc_users WHERE reseller_id={reseller_id}"
        users = db.fetch_query(query)
        db.close_connection()
        users_dict = {user[0]: user[1] for user in users}
        return AppHelper.add_status_code({"status": 200, "data":users_dict})

class GetResellerRemainings(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        details = { 
               'remaining_minutes': 0,
               'remaining_extensions':0,
               'remaining_dides':0
        }
        reseller_id = get_jwt_identity()
        query = f"SELECT remaining_minutes FROM rc_billing WHERE user_id={reseller_id}"
        info = db.fetch_query(query)
        if info and len(info) > 0:
           details['remaining_minutes'] = info[0][0]

        query = f"SELECT extensions_limit FROM rc_users WHERE id={reseller_id}"
        info = db.fetch_query(query)
        if info and len(info) > 0:
           details['remaining_extensions'] = info[0][0]

        query = f"SELECT count(id) FROM rc_redirect_did WHERE reseller_id={reseller_id} and user_id is null"
        info = db.fetch_query(query)
        if info and len(info) > 0:
           details['remaining_dides'] = info[0][0]
  
        return AppHelper.add_status_code({"status": 200, "data":details})

class userMultipleActivity(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("update_user", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()

            # Ensure 'id' field is present
            if 'id' not in data:
                return AppHelper.add_status_code({"status": 400, "message": "ID field is missing"})

            detail_ids = data['id']
            is_active = data['is_active']

            # Convert to list if it's a single value
            if isinstance(detail_ids, int):
                detail_ids = [detail_ids]
            elif not isinstance(detail_ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "Invalid ID format, must be an integer or list"})

            if not detail_ids:  # Check if the list is empty
                return AppHelper.add_status_code({"status": 400, "message": "ID list cannot be empty"})

            # Check if records exist before attempting updation
            placeholders = ','.join(['%s'] * len(detail_ids))
            check_query = f"SELECT COUNT(*) FROM rc_users WHERE id IN ({placeholders})"
            existing_count = db.fetch_query(check_query, tuple(detail_ids))[0][0]

            if existing_count == 0:
                return AppHelper.add_status_code({"status": 404, "message": "No matching records found"})

            # Delete matching records
            update_query = f"update rc_users set is_active='{is_active}' WHERE id IN ({placeholders})"
            logwrite(f"Update Multiple Value: {update_query}")
            updated = db.execute_query(update_query, tuple(detail_ids))

            if updated:
                return AppHelper.add_status_code({"status": 200, "message": f"{existing_count} detail(s) updated successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "updated failed"})

        except Exception as e:
            logwrite(f"Failed to delete details. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal server error"})
        
        finally:
            db.close_connection()
