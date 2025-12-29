from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite


import random

class DIDResource(Resource):

    def get_duration(self, db, didnumber):
        query = f"SELECT sum(billsec) FROM cdr WHERE did_number='{didnumber}' AND user_id IS NOT NULL"
        records = db.fetch_query(query)
        if records and records[0][0] is not None:
            total_seconds = records[0][0]
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return '00:00:00' 

    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("create_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
    
            data = request.json
    
            didnumber = data.get('didnumber')
            carrier_name = data.get('carrier_name')
            if not didnumber:
                return AppHelper.add_status_code({"status": 400, "message": "didnumber is required"})
            if not carrier_name:
                return AppHelper.add_status_code({"status": 400, "message": "carrier_name is required"})

            # Check if the didnumber already exists
            query = f"SELECT id FROM rc_redirect_did WHERE didnumber = '{didnumber}'"
            if db.fetch_query(query):
                return AppHelper.add_status_code({"status": 400, "message": "didnumber already exists"}) 
    
            user_id = data.get('user_id')  # Optional
            redirect_group_id = data.get('redirect_group_id')  # Optional
            status = data.get('status', True)  # Default to True if not provided
            description = data.get('description', '')  # Default to empty string if not provided
            recording = data.get('recording', False)  # Default to False if not provided
            reseller_id = data.get('reseller_id')

            ivr_options = data.get('ivr_options')
            if not ivr_options:
                ivr_options = 'no'

            #check if the redirect_group_id is belongs to user_id
            if redirect_group_id:
               query = f"""SELECT id FROM rc_redirect_groups WHERE user_id={user_id} AND 
                                                                 id={redirect_group_id}""" 
               if not db.fetch_query(query):
                   return AppHelper.add_status_code({"status": 400, "message": "Redirect Group not belongs to user"}) 
    
            query = f"""INSERT INTO rc_redirect_did 
                        (didnumber, user_id, redirect_group_id, status, description, recording, carrier_name, reseller_id,ivr_options) 
                        VALUES ('{didnumber}', {user_id or 'NULL'}, {redirect_group_id or 'NULL'}, 
                                {status}, '{description}', {recording}, '{carrier_name}', {reseller_id or 'NULL'},'{ivr_options}')"""
            logwrite(f"Insert DID Number: {query}")
            
            db.execute_query(query)
    
            return AppHelper.add_status_code({"status": 200, "message": "Redirect DID created successfully"})
        except Exception as e:
            logwrite(f"Failed to create redirect DID Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})

    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
    
            did_id = request.args.get('id')
            status = request.args.get('status')
            cond = "WHERE 1=1"
            if did_id:
               cond = f" AND rrd.id={did_id}"

            if status == '1':
                cond += f" AND rrd.is_suspended = 1"
            elif status:
                cond += f" AND rrd.status = '{status}' AND is_suspended=0"
                
    
            query = f"""SELECT rrd.id,rrd.didnumber,rrd.user_id,rc_users.username,rrd.redirect_group_id,rrg.group_name redirect_group_name,
                               rrd.status,rrd.description,rrd.recording,rrd.carrier_name,rrd.ivr_options,rrd.is_suspended,rrd.reseller_id,ru.username resellername,
                               TO_CHAR(rrd.created_at,'YYYY:MM:DD HH24:MI:SS') created_at,
                               TO_CHAR(rrd.updated_at,'YYYY:MM:DD HH24:MI:SS') updated_at
                        FROM rc_redirect_did rrd LEFT JOIN rc_users ON rrd.user_id=rc_users.id 
                             LEFT JOIN rc_users ru ON rrd.reseller_id=ru.id
                             LEFT JOIN rc_redirect_groups rrg ON rrd.redirect_group_id = rrg.id
                        {cond}"""
            logwrite(f"DID Resource: {query}")
            response = db.fetch_query(query,None,True)
             
            if not response:
                return AppHelper.add_status_code({"status": 404, "message": "Redirect DID not found"})
    
            return AppHelper.add_status_code({"status": 200, "data": response})
        except Exception as e:
            logwrite(f"Failed to fetch redirect DID Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})


    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("update_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
    
            data = request.json
            logwrite(f"Data Testing: {data}")
            did_id = data.get('id')
            if not did_id:
                return AppHelper.add_status_code({"status": 400, "message": "id is required"})
    
            updates = []
    
            # Helper: convert empty string to NULL else wrap in quotes if string
            def format_value(val, is_str=False):
                if val == "" or val is None:
                    return "NULL"
                if isinstance(val, bool):
                    return "true" if val else "false"
                if is_str:
                    return f"'{val}'"
                return str(val)
    
            user_id = data.get("user_id")
            redirect_group_id = data.get("redirect_group_id")

            if not user_id:
               data["redirect_group_id"] = ""
    
            # Validation: if redirect_group_id is provided, check belongs to user_id
            if redirect_group_id not in (None, "") and user_id not in (None,""):
                query = f"""
                    SELECT id FROM rc_redirect_groups 
                    WHERE user_id = {user_id} AND id = {redirect_group_id}
                """
                if not db.fetch_query(query): #if the redirect_group_id not belongs to user then reset it
                   data["redirect_group_id"] = ""
                   
    
            # Fields
            if "user_id" in data:
                updates.append(f"user_id = {format_value(user_id)}")
    
            if "redirect_group_id" in data:
                updates.append(f"redirect_group_id = {format_value(redirect_group_id)}")
    
            if "status" in data:
                updates.append(f"status = {format_value(data['status'])}")
    
            if "description" in data:
                updates.append(f"description = {format_value(data['description'], is_str=True)}")
    
            if "recording" in data:
                updates.append(f"recording = {format_value(data['recording'])}")
    
            if "carrier_name" in data:
                updates.append(f"carrier_name = {format_value(data['carrier_name'], is_str=True)}")
    
            if "reseller_id" in data:
                updates.append(f"reseller_id = {format_value(data['reseller_id'])}")
    
            if "ivr_options" in data:
                updates.append(f"ivr_options = {format_value(data['ivr_options'], is_str=True)}")
    
            if "didnumber" in data:
                updates.append(f"didnumber = {format_value(data['didnumber'], is_str=True)}")
    
            if "is_suspended" in data:
                updates.append(f"is_suspended = {format_value(data['is_suspended'])}")
    
            if not updates:
                return AppHelper.add_status_code({"status": 400, "message": "No valid fields provided to update"})
    
            # Always update updated_at
            updates.append("updated_at = NOW()")
    
            update_query = f"UPDATE rc_redirect_did SET {', '.join(updates)} WHERE id = {did_id}"
            logwrite(f"Update Testing: {update_query}")
            db.execute_query(update_query)
    
            return AppHelper.add_status_code({"status": 200, "message": "Redirect DID updated successfully"})
    
        except Exception as e:
            logwrite(f"Failed to update redirect DID Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})
 
 

class UserDidResource(Resource):
      @jwt_required()
      def get(self): #Fetch one record or multiple record
        try:
             db = AppHelper.get_db()
             if not AppHelper.has_permission("list_userdidresource",db):
                db.close_connection()
                return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
             
             user_id = get_jwt_identity() 
             status = request.args.get('status')

             query = """SELECT rmd.id,rmd.didnumber,rmd.user_id,rcu.username,rmd.status,
                               rmd.description,rmd.redirect_group_id,rmd.recording,rmd.carrier_name,rmd.ivr_options,rmd.is_suspended,
                               TO_CHAR(rmd.created_at,'YYYY:MM:DD HH24:MI:SS') created_at,
                               TO_CHAR(rmd.updated_at,'YYYY:MM:DD HH24:MI:SS') updated_at,
                               rrg.group_name
                    FROM rc_redirect_did rmd
                    LEFT JOIN rc_redirect_groups rrg ON rmd.redirect_group_id = rrg.id
                    LEFT JOIN rc_users rcu ON rmd.user_id=rcu.id"""
             query = query + f" WHERE rmd.user_id={user_id} AND rmd.is_suspended=0"
             if status:
                query += f" AND rmd.status = '{status}'"
             query = query + " ORDER BY rmd.didnumber desc"
             logwrite(f"User DID:{query}")
             didnumbers = db.fetch_query(query)
             res = [{'id': didnumber[0],'didnumber':didnumber[1],'user_id':didnumber[2],'username':didnumber[3],'status':didnumber[4],'description':didnumber[5],'redirect_group_id':didnumber[6],'recording':didnumber[7],'carrier_name':didnumber[8],'ivr_options':didnumber[9],'is_suspended':didnumber[10],'created_at':didnumber[11],'updated_at':didnumber[12],'redirect_group_name': didnumber[13]} for didnumber in didnumbers ]
             return AppHelper.add_status_code({"status":200,"data":res})
        except Exception as e:
             logwrite(f"Failed to list user. Error: {str(e)}") 
             return AppHelper.add_status_code({"status":400, "message": "Failed to list user did"})

      @jwt_required()
      def put(self): 
        #try:
          db = AppHelper.get_db()
          if not AppHelper.has_permission("update_userdidresource",db):
             db.close_connection()
             return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
          data = request.get_json()
          
          user_id = get_jwt_identity()
          update_query = "UPDATE rc_redirect_did SET "
          update_values = []
          # Helper: convert empty string to NULL else wrap in quotes if string
          def format_value(val, is_str=False):
              if val == "" or val is None:
                  return "NULL"
              if isinstance(val, bool):
                  return "true" if val else "false"
              if is_str:
                  return f"'{val}'"
              return str(val)
    
      
          if 'id' not in data:
              db.close_connection()
              return AppHelper.add_status_code({"status": 400, "message": "Record id field is missing"})

          if 'description' in data:
              update_values.append(f"description='{data['description']}'")

          if 'recording' in data:
              update_values.append(f"recording='{data['recording']}'")

          if 'ivr_options' in data:
              update_values.append(f"ivr_options='{data['ivr_options']}'")

          if 'status' in data:
              update_values.append(f"status='{data['status']}'")

          #Validation: if redirect_group_id is provided, check belongs to user_id
          redirect_group_id = data.get("redirect_group_id")
          if redirect_group_id not in (None, ""):
              query = f"""
                  SELECT id FROM rc_redirect_groups 
                  WHERE user_id = {user_id} AND id = {redirect_group_id}
              """
              if not db.fetch_query(query): #if the redirect_group_id not belongs to user then reset it
                 data["redirect_group_id"] = ""

          if 'redirect_group_id' in data:
              update_values.append(f"redirect_group_id={format_value(data['redirect_group_id'])}")

          if not update_values:
              db.close_connection()
              return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
          
          update_values.append("updated_at = NOW()")
      
          rid=data['id']
          update_query += ','.join(update_values)
          update_query += f" WHERE id={rid} AND user_id={user_id}"
          
          if db.execute_query(update_query):
             return AppHelper.add_status_code({"status": 200, "message": "DIDnumber updated successfully"})
          else:
             return AppHelper.add_status_code({"status": 300, "message": "DIDNumber updation Failed"})
        #except Exception as e:
        #    logwrite(f"Failed to update user DID Error: {str(e)}") 
        # None   return AppHelper.add_status_code({"status":400, "message": "Failed to update user did"})

class GetUserDid(Resource):
      @jwt_required()
      def get(self): #Fetch users DIDes
          db = AppHelper.get_db()
          if not AppHelper.has_permission("list_did",db):
             db.close_connection()
             return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
          user_id = request.args.get('user_id')
          if not user_id or user_id == "":
                 return AppHelper.add_status_code({"status":400, "message": "user_id argument missing"})

          query = f"""SELECT didnumber
                FROM rc_manage_did 
                WHERE user_id={user_id}"""
          query = query + " ORDER BY id"
          didnumbers = db.fetch_query(query)
          flat_list = [item for sublist in didnumbers for item in sublist]
          return AppHelper.add_status_code({"status":200,"data":flat_list})

class GetUserProfileDid(Resource):
      @jwt_required()
      def get(self): #Fetch users DIDes
          db = AppHelper.get_db()
          if not AppHelper.has_permission("list_userdidresource",db):
             db.close_connection()
             return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
          user_id = get_jwt_identity()
          query = f"""SELECT didnumber
                FROM rc_manage_did 
                WHERE user_id={user_id}"""
          query = query + " ORDER BY id"
          didnumbers = db.fetch_query(query)
          flat_list = [item for sublist in didnumbers for item in sublist]
          return AppHelper.add_status_code({"status":200,"data":flat_list})

class GetDidFromGroup(Resource):
      @jwt_required()
      def get(self): #Fetch users DIDes
          db = AppHelper.get_db()
          group_id = request.args.get('group_id')
          if not group_id:
             return AppHelper.add_status_code({"status":303,"message":"group_id missing"})

          query = f"""SELECT didnumber
                FROM rc_redirect_did 
                WHERE redirect_group_id={group_id} AND is_suspended=0"""
          query = query + " ORDER BY id"
          numbers = db.fetch_query(query)
          didnumbers = [item[0] for item in numbers]
          return AppHelper.add_status_code({"status":200,"data":didnumbers})

## Suspended DID Number ##
class MultipleDidSuspend(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            logwrite(f"Suspension Request Data: {data}")

            ids = data.get('ids')  # expecting a list of IDs
            if not ids or not isinstance(ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "ids (array) is required"})
            is_suspended = data.get('is_suspended')
            # Prepare the SQL IN clause
            placeholders = ','.join(str(int(i)) for i in ids)  # Ensure integers
            update_query = f"""
                UPDATE rc_redirect_did 
                SET is_suspended = {is_suspended}, updated_at = NOW() 
                WHERE id IN ({placeholders})
            """
            logwrite(f"Update Query: {update_query}")
            db.execute_query(update_query)

            return AppHelper.add_status_code({"status": 200, "message": "DIDs suspended successfully"})

        except Exception as e:
            logwrite(f"Failed to suspend DIDs. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})
        
## Active/Deactive DID Number ##
class MultipleActiveDeactive(Resource):
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("update_userdidresource", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.json
            logwrite(f"Request Data: {data}")

            ids = data.get('ids')  # expecting a list of IDs
            if not ids or not isinstance(ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "ids (array) is required"})
            status = data.get('status')
            # Prepare the SQL IN clause
            placeholders = ','.join(str(int(i)) for i in ids)  # Ensure integers
            update_query = f"""
                UPDATE rc_redirect_did 
                SET status = {status}, updated_at = NOW() 
                WHERE id IN ({placeholders})
            """
            logwrite(f"Update Query: {update_query}")
            db.execute_query(update_query)

            return AppHelper.add_status_code({"status": 200, "message": "DIDs updated successfully"})

        except Exception as e:
            logwrite(f"Failed to active deactive DIDs. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})

