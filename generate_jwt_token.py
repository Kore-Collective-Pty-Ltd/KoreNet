#!/usr/bin/env python3
import jwt
import datetime
import sys

def generate_jwt_token():
    secret = 'KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade'
    payload = {
        'sub': 'system',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        'iat': datetime.datetime.utcnow(),
        'roles': 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read'
    }
    token = jwt.encode(payload, secret, algorithm='HS256')
    return token

if __name__ == "__main__":
    print(generate_jwt_token())
