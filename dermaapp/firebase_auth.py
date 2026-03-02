# dermaapp/firebase_auth.py
import firebase_admin
from firebase_admin import credentials, auth
import os
from pathlib import Path

# Get the path to derma-key.json in the same directory as this file
BASE_DIR = Path(__file__).resolve().parent
FIREBASE_KEY_PATH = BASE_DIR / 'derma-97d8b-firebase-adminsdk-fbsvc-639dcc690f.json'

# Initialize Firebase Admin SDK
cred = credentials.Certificate(str(FIREBASE_KEY_PATH))
firebase_admin.initialize_app(cred)

def verify_firebase_token(id_token):
    """
    Verify Firebase ID token from frontend
    Returns decoded token with user info
    """
    try:
        decoded_token = auth.verify_id_token(id_token)
        return {
            'success': True,
            'uid': decoded_token['uid'],
            'email': decoded_token.get('email'),
            'name': decoded_token.get('name'),
            'picture': decoded_token.get('picture')
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def create_firebase_user(email, password, full_name=None, phone_number=None):
    """
    Create a new user in Firebase Authentication
    Returns user info or error
    """
    try:
        user_data = {
            'email': email,
            'password': password,
            'email_verified': False,
        }
        
        if full_name:
            user_data['display_name'] = full_name
        
        if phone_number:
            user_data['phone_number'] = phone_number
        
        # Create user in Firebase
        firebase_user = auth.create_user(**user_data)
        
        return {
            'success': True,
            'uid': firebase_user.uid,
            'email': firebase_user.email,
            'display_name': firebase_user.display_name,
            'phone_number': firebase_user.phone_number
        }
    
    except auth.EmailAlreadyExistsError:
        return {
            'success': False,
            'error': 'Email already exists'
        }
    except auth.PhoneNumberAlreadyExistsError:
        return {
            'success': False,
            'error': 'Phone number already exists'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def update_firebase_user(uid, email=None, password=None, display_name=None, phone_number=None):
    """
    Update existing Firebase user
    """
    try:
        update_data = {}
        
        if email:
            update_data['email'] = email
        if password:
            update_data['password'] = password
        if display_name:
            update_data['display_name'] = display_name
        if phone_number:
            update_data['phone_number'] = phone_number
        
        firebase_user = auth.update_user(uid, **update_data)
        
        return {
            'success': True,
            'uid': firebase_user.uid
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def delete_firebase_user(uid):
    """
    Delete user from Firebase Authentication
    """
    try:
        auth.delete_user(uid)
        return {
            'success': True,
            'message': 'User deleted successfully'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def get_firebase_user(uid):
    """
    Get user info from Firebase by UID
    """
    try:
        firebase_user = auth.get_user(uid)
        return {
            'success': True,
            'uid': firebase_user.uid,
            'email': firebase_user.email,
            'display_name': firebase_user.display_name,
            'phone_number': firebase_user.phone_number,
            'email_verified': firebase_user.email_verified
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }