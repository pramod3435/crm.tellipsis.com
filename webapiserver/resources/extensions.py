from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import random
import string
import os

class ExtensionResource(Resource):

    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_extension",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        extension_id = request.args.get('extension_id')
        active = request.args.get('active')
        query = """SELECT subscriber.id,subscriber.username,subscriber.password,subscriber.user_id,rc_users.username,
                          rc_users.reseller_id,rc_users.extensions_limit,subscriber.callerid,subscriber.active,subscriber.description
                   FROM subscriber 
                   LEFT JOIN rc_users ON subscriber.user_id=rc_users.id
                   """
         
        if AppHelper.is_reseller(db):
            uid = get_jwt_identity()
            reseller_users = db.fetch_query("SELECT id FROM rc_users where  reseller_id= %s", (uid,))
            ids = tuple(user[0] for user in reseller_users)
            query = query + f" WHERE rc_users.id in %s" % (ids,)
        
        if extension_id: #get the particular role details
           query = query + f" WHERE subscriber.id={extension_id}"

        if active and active != 'undefined':
                query = query + f" WHERE subscriber.active={active}"

        query = query + " ORDER BY subscriber.id"

        extensions = db.fetch_query(query)
        db.close_connection()

        res = []
        if len(extensions) > 0:
           res = [{'id': extension[0],'extension':extension[1],'password':extension[2],'user_id':extension[3],'username':extension[4],'reseller_id':extension[5],'extensions_limit':extension[6],'callerid':extension[7],'active':extension[8],'description':extension[9]} for extension in extensions]

        return AppHelper.add_status_code({"status":200,"data":res})


    @jwt_required()
    def post(self): 
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_extension", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

            data = request.get_json()
            logwrite(f"Extension create API data = , {data}")
            if 'num_extensions' not in data:
               return AppHelper.add_status_code({"status": 400, "message": "Start range or number of extensions is missing"})

            num_extensions = int(data['num_extensions'])
            domain = os.getenv('KAM_IP') 
            user_id = data['user_id']

            query = f"SELECT extensions_limit FROM rc_users WHERE id={user_id}";
            extensions_limit = db.fetch_query(query)[0][0];

            query = f"SELECT count(*) FROM subscriber WHERE user_id={user_id}";
            extensions_created = db.fetch_query(query)[0][0];

            remaining = extensions_limit - extensions_created;
            if(remaining < 1):
              return AppHelper.add_status_code({"status":403,
                                                "data":{"Total Created":extensions_created,
                                                        "Total Allowed":extensions_limit
                                                        },
                                                "message":"Extensions limit reached..."})
            if( (remaining - num_extensions) < 0 ):
              return AppHelper.add_status_code({"status":403,
                                                "data":{"Total Created":extensions_created,
                                                        "Total Allowed":extensions_limit,
                                                        "Total Remaining":remaining,
                                                        "Requested" : num_extensions
                                                        },
                                                "message":f"Extensions limit reached...{remaining} Remaining "})


            #match against alocated extension limits
            #Get the maximum existing extension
            query = "SELECT MAX(username) FROM subscriber WHERE username ~ '^[0-9]+$'"
            info = db.fetch_query(query)
            max_extension = 10000
            if info and info[0][0] is not None:
                max_extension = int(info[0][0])

            # Generate and insert extensions
            extensions_data = []
             # Generate extensions in sequence and random passwords
            for i in range(num_extensions):
               max_extension += 1
               extension = str(max_extension)
               password = ''.join(random.choices(string.ascii_letters + string.digits,k=random.randint(8, 16)))  # Random password with varying length
               #callerid = random.randint(1000000000, 9999999999)
               callerid = ""
               query = f"""INSERT INTO subscriber (username, password, domain, user_id, callerid) 
                            VALUES ('{extension}', '{password}', '{domain}', '{user_id}', '{callerid}')"""
               resp = db.execute_query(query)
               extensions_data.append({'extension': extension, 'password': password, 'callerid': callerid,'domain':domain})
            return AppHelper.add_status_code({"status": 200, "data": extensions_data, "message": "Extensions Created Successfully."})
        except Exception as e:
            logwrite(f"Failed to create extensions. Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to create Extensions"})
        finally:
            db.close_connection()


    @jwt_required()
    def put(self): #Update Extension 
        try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("update_extension",db):
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           data = request.get_json()
           update_query = f"UPDATE subscriber SET "
           update_values = []
    
           if 'extension_id' not in data:
               return AppHelper.add_status_code({"status": 400, "message": "Extensions id field is missing"})

           extension_id = data["extension_id"] 
           query = f"SELECT username,user_id,password,active,callerid,description FROM subscriber WHERE id={extension_id}"
           extension,user_id,password,active,caller_id,description = db.fetch_query(query)[0]
    
           if 'password' in data and data['password'] and password != data['password']: 
                  update_values.append(f"password='{data['password']}'")

           if 'extension' in data and data['extension'] and extension != data['extension']:
               query = f"SELECT COUNT(*) FROM subscriber WHERE username='{data['extension']}' and id !={extension_id}"
               if db.fetch_query(query)[0][0] > 0:
                  return AppHelper.add_status_code({"status": 400, "message": f"{data['extension']} Extension Already Exist.."})
               update_values.append(f"username='{data['extension']}'")
               AppHelper.unlink_extension(db,extension)

           if 'user_id' in data and user_id != data['user_id']:
                 update_values.append(f"user_id='{data['user_id']}'")
                 AppHelper.unlink_extension(db,extension)

           if 'active' in data and active != data['active']: 
                 update_values.append(f"active='{data['active']}'")    

           if 'caller_id' in data and caller_id != data['caller_id']:
                  update_values.append(f"callerid='{data['caller_id']}'")

           if 'description' in data and description != data['description']:
                  update_values.append(f"description='{data['description']}'")

           if not update_values:
              return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
    
           extension_id = data['extension_id']
           update_query += ', '.join(update_values)
           update_query += f" WHERE id = {extension_id}"
           
           if db.execute_query(update_query):
              return AppHelper.add_status_code({"status": 200, "message": "extension updated successfully"})
           else:
              return AppHelper.add_status_code({"status": 300, "message": "Extension updation Failed"})
        except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
        finally:
           db.close_connection()

    @jwt_required()
    def delete(self): #Update Extension 
      try:
        db = AppHelper.get_db()
        if not AppHelper.has_permission("delete_extension",db):
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        data = request.get_json()
    
        if 'extension_id' not in data:
            return AppHelper.add_status_code({"status": 400, "message": "Extensions id field is missing"})

        #Get extension from extension id
        extension_id = data["extension_id"] 
        query = f"SELECT username FROM subscriber WHERE id={extension_id}"
        extension = db.fetch_query(query)[0][0]

        AppHelper.unlink_extension(db,extension)

        #Finally Delete this extension
        query = f"DELETE FROM subscriber WHERE username='{extension}'"
        if db.execute_query(query):
           return AppHelper.add_status_code({"status": 200, "message": "Extension Deleted Successfully"})
        else:
           return AppHelper.add_status_code({"status": 300, "message": "Extension Deletion Failed"})
      except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
      finally:
         db.close_connection()
         logwrite("DB closed successfully")
    

class GetUserExtensions(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
      try:
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_extension",db):
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = request.args.get('user_id')
        if not user_id:
           return AppHelper.add_status_code({"status":403,"message":"user_id argument is missing"})

        query = f"""SELECT subscriber.username
                   FROM subscriber 
                   WHERE subscriber.user_id={user_id} AND subscriber.active=true
                   ORDER BY subscriber.id
                   """
        extensions = db.fetch_query(query)
        res = [ extension[0] for extension in extensions]
        return AppHelper.add_status_code({"status":200,"data":res})
      except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
      finally:
         db.close_connection()
         logwrite("DB closed successfully")

class GetUserProfileExtensions(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_extension",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity() 
        query = f"""SELECT subscriber.username
                   FROM subscriber
                   WHERE subscriber.user_id={user_id} AND subscriber.active=true
                   ORDER BY subscriber.id
                   """
        extensions = db.fetch_query(query)
        db.close_connection()
        res = [ extension[0] for extension in extensions]
        return AppHelper.add_status_code({"status":200,"data":res})

