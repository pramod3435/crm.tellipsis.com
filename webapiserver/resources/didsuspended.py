from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

import random

class DidSuspend(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_suspended_did",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        query = """SELECT rmd.id,rmd.didnumber,rmd.user_id,rmd.is_suspended,rcu.username,rmd.service_type,rmd.is_active,
                          rmd.details,rmd.description,rmd.created_date,rmd.updated_date
                   FROM rc_manage_did rmd 
                   LEFT JOIN rc_users rcu ON rmd.user_id=rcu.id
                   WHERE rmd.is_suspended=1
                   ORDER BY rmd.id"""
        didnumbers = db.fetch_query(query)
        res = [{'id': didnumber[0],'didnumber':didnumber[1],'user_id':didnumber[2],'is_suspended':didnumber[3],'username':didnumber[4],'service_type':didnumber[5],'is_active':didnumber[6],'details':didnumber[7],'description':didnumber[8],'created_date':didnumber[9],'updated_date':didnumber[10]} for didnumber in didnumbers ]
        return AppHelper.add_status_code({"status":200,"data":res})
