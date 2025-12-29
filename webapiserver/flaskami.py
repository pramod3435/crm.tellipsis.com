#!/usr/bin/env python3
from flask import Flask, jsonify, request
from dotenv import load_dotenv
import asterisk.manager
import os
import subprocess
import re

load_dotenv()

app = Flask(__name__)

# Connect to Asterisk AMI
manager = asterisk.manager.Manager()
manager.connect(os.getenv("AMI_HOST"), int(os.getenv("AMI_PORT")))
manager.login(os.getenv("AMI_USERNAME"), os.getenv("AMI_SECRET"))

@app.route('/hangup', methods=['POST'])
def hangup():
    try:
        data = request.json
        channel = data.get('CallReference')

        if not channel:
            return jsonify({'status': 'Failed', 'message': 'CallReference variable not found'}), 400

        res = manager.hangup(channel)

        if res.get('Response') == 'Success':
            return jsonify({'status': 'success', 'message': 'Call Hangup Success'}), 200
        else:
            return jsonify({'status': 'error', 'message': 'Call Hangup Failed'}), 500

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500



@app.route('/registrations', methods=['GET'])
def get_registrations():
    entries = []
    try:
        # Run the Asterisk CLI command
        output = subprocess.check_output(["/usr/local/asterisk/sbin/asterisk", "-rx", "pjsip show registrations"], text=True)
        # Match valid registration lines using regex
        pattern = re.compile(r'^(\S+?)/\S+\s+\S+\s+(\w+)\s+\(exp\..*?\)$')

        for line in output.splitlines():
            line = line.strip()
            if not line or line.startswith('=') or line.startswith('<') or line.startswith('Objects found'):
                continue

            match = pattern.match(line)
            if match:
                endpoint = match.group(1)
                status = match.group(2)
                entries.append({
                    "endpoint": endpoint,
                    "state": status
                })

        return jsonify({'status': 'success', 'data': entries}), 200

    except subprocess.CalledProcessError as e:
        return jsonify({'status': 'error', 'message': f'Command failed: {str(e)}'}), 500
    except Exception as ex:
        return jsonify({'status': 'error', 'message': str(ex)}), 500

@app.route('/carrierreload', methods=['GET'])
def trunk_reload():
    try:
        output = subprocess.check_output(
            ["/usr/local/asterisk/sbin/asterisk", "-rx", "core reload"],
            text=True
        )
        return jsonify({'status': 'success', 'message': 'Asterisk core reloaded', 'output': output.strip()}), 200
    except subprocess.CalledProcessError as e:
        return jsonify({'status': 'error', 'message': f'Command failed: {str(e)}'}), 500
    except Exception as ex:
        return jsonify({'status': 'error', 'message': str(ex)}), 500



if __name__ == '__main__':
    app.run(debug=True, port=5010, host='localhost')

