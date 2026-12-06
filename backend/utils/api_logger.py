from flask import request
from flask_jwt_extended import get_jwt_identity

from models.api_log import ApiLog


def create_api_log(action):
    user_id = get_jwt_identity()

    return ApiLog(
        user_id=int(user_id) if user_id else None,
        method=request.method,
        endpoint=request.path,
        action=action
    )