from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import requests

class CallHangup(Resource):
    @jwt_required()
    def post(self): #Fetch one record or multiple record
        data = request.json
        channel = data.get('CallReference')
        if not channel:
           return AppHelper.add_status_code({"status":300,"message": "CallReference field required."})

        url = "http://127.0.0.1:5010/hangup";
        payload = {'CallReference': channel }
        try:
           response = requests.post(url, json=payload)
           if response.status_code == 200:
               response_data = response.json()
               status = response.status_code
               message = response_data['message']
           else:
               status = response.status_code
               message = "Call Hangup Failed"
        except requests.exceptions.RequestException as e:
               status = 500
               message = "URL not working"
        return AppHelper.add_status_code({"status":status, "message": message})

