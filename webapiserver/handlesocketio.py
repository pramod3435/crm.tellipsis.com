#!/usr/bin/env python3
import eventlet
eventlet.monkey_patch()

from flask_cors import CORS,cross_origin
from flask import Flask, request, jsonify,Response
from flask_socketio import SocketIO, emit
from flask_restful import Resource, Api
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from threading import Thread
from werkzeug.security import generate_password_hash,check_password_hash
from pprint import pprint
from dotenv import load_dotenv
load_dotenv()

import redis

import json
import base64
import time
import re
from libs.logfile import logwrite
from datetime import datetime
import bcrypt
import csv
import psutil
import random
import string
import os

from libs.db import DatabaseConnection
from libs.app_helper import AppHelper

load_dotenv() #load the .env file 
app = Flask(__name__)
app.config['SECRET_KEY'] = '004f5d4e161a7dd2d17fdae47f'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 3600 * 10 # Token expiration time in seconds (10 hour) - Change as needed
app.config['JWT_TOKEN_LOCATION'] = ['headers', 'cookies']
app.config['JWT_COOKIE_CSRF_PROTECT'] = False  # Set to True if CSRF protection is needed
app.config['DEBUG'] = True

#CORS(app)
api = Api(app)
jwt = JWTManager(app)
socketio = SocketIO(app,cors_allowed_origins="*",ping_timeout=5)
#CORS(app, resources={r"/*": {"origins": "*.dev.ringoncore.com"}})
CORS(app, resources={r"/*": {"origins": "*"}})

# Initialize Redis client
redis_client = redis.StrictRedis(host=os.getenv('REDIS_HOST'), port=os.getenv('REDIS_PORT'),decode_responses=True)

def emit_call_details():
    info = redis_client.hgetall('call_detail_hash')
    socketio.emit('call_details', {'from': 'server', 'data': info})
 
# Define a function to listen for messages on the Redis channel
def listen_for_messages():
    pubsub = redis_client.pubsub()
    pubsub.subscribe('call_detail_hash')
    for message in pubsub.listen():
        if message['type'] == 'message':
           emit_call_details()

def periodic_broadcast():
    while True:
        time.sleep(4)
        emit_call_details()

@socketio.on('connect')
def handle_connect():
    logwrite(f"Client connected: {request.sid}")
    socketio.emit('call_details', {'message': 'Welcome! You are now connected.'}, room=request.sid)
    emit_call_details()

@socketio.on('disconnect')
def handle_disconnect():
    logwrite(f"Client disconnected: {request.sid}")

if __name__ == '__main__':
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':  # Only run in main process
       thread = Thread(target=periodic_broadcast)
       thread.daemon = True
       thread.start() 
    socketio.run(app,host='0.0.0.0',port=5011, debug=True)
    #app.run('0.0.0.0',port=5000,debug=True)

