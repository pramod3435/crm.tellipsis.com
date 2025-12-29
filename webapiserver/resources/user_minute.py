from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import random

class UserMinute(Resource):
    
      @jwt_required()
      def get(self): 
        try:
             db = AppHelper.get_db()
             if not AppHelper.has_permission("list_userminutes",db):
                db.close_connection()
                return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
             user_id = get_jwt_identity() 
             query = """SELECT user_id,total_used_minutes,total_minutes,remaining_minutes
                   FROM rc_billing """
             query = query + f" WHERE user_id={user_id}"
             logwrite(f"User Minutes:{query}")
             usermints = db.fetch_query(query)
             res = [{'user_id': usermint[0],'total_used_minutes':usermint[1],'total_minutes':usermint[2],'remaining_minutes':usermint[3]} for usermint in usermints ]
             return AppHelper.add_status_code({"status":200,"data":res})
        except Exception as e:
             logwrite(f"Failed to list userminutes. Error: {str(e)}") 
             return AppHelper.add_status_code({"status":400, "message": "Failed to list User Minutes"})