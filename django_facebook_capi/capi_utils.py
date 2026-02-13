import requests
import hashlib
import datetime
import json
import logging
from django.conf import settings
from .models import FacebookEventLog

# Set up logger
logger = logging.getLogger(__name__)

ACCESS_TOKEN = getattr(settings, 'FACEBOOK_CAPI_ACCESS_TOKEN', '')
PIXEL_ID = getattr(settings, 'FACEBOOK_PIXEL_ID', '')
CAPI_URL = f'https://graph.facebook.com/v18.0/{PIXEL_ID}/events'

def hash_data(data):
    if data:
        try:
            return hashlib.sha256(data.strip().lower().encode()).hexdigest()
        except Exception as e:
            logger.warning(f"Error hashing data: {e}")
            return None
    return None

def get_client_ip(request):
    try:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    except Exception:
        return None

def extract_user_data(request):
    try:
        data = {
            'client_ip_address': get_client_ip(request),
            'client_user_agent': request.META.get('HTTP_USER_AGENT'),
            'fbc': request.COOKIES.get('_fbc'),
            'fbp': request.COOKIES.get('_fbp'),
        }
        # Attempt to get email/phone from POST if available, safely
        try:
            if request.method == 'POST':
                data['email'] = hash_data(request.POST.get('email'))
                data['phone'] = hash_data(request.POST.get('phone'))
        except Exception:
            # If request.POST fails (e.g. strict JSON body), ignore
            pass
        return data
    except Exception as e:
        logger.error(f"Error extracting user data: {e}")
        return {}

def send_event(event_name, user_data, custom_data=None, event_source_url=None, test_event_code=None):
    try:
        payload = {
            'data': [
                {
                    'event_name': event_name,
                    'event_time': int(datetime.datetime.now().timestamp()),
                    'user_data': user_data,
                    'custom_data': custom_data or {},
                    'event_source_url': event_source_url,
                    'action_source': 'website',
                }
            ],
        }

        if test_event_code:
            payload['test_event_code'] = test_event_code

        headers = {'Content-Type': 'application/json'}

        # Send access_token as query param as per standard Graph API
        params = {'access_token': ACCESS_TOKEN}

        response = requests.post(CAPI_URL, params=params, headers=headers, json=payload, timeout=5)

        # Log to DB safely
        try:
            FacebookEventLog.objects.create(
                event_name=event_name,
                status_code=response.status_code,
                response_text=response.text,
                source_url=event_source_url,
            )
        except Exception as db_e:
            logger.error(f"Failed to log Facebook event to DB: {db_e}")

        return response.status_code, response.text

    except Exception as e:
        logger.error(f"Failed to send Facebook event: {e}")
        # Return a safe error response
        return None, str(e)

def fb_page_view(request, url=None, user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='PageView',
        user_data=final_user_data,
        event_source_url=url or request.build_absolute_uri()
    )

def fb_view_content(request, content_name=None, content_category=None, content_ids=None, user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='ViewContent',
        user_data=final_user_data,
        custom_data={
            'content_name': content_name,
            'content_category': content_category,
            'content_ids': content_ids or [],
        },
        event_source_url=request.build_absolute_uri()
    )

def fb_lead_form_submission(request, user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='Lead',
        user_data=final_user_data,
        event_source_url=request.build_absolute_uri()
    )

def fb_add_to_cart(request, content_ids=None, value=None, currency='INR', user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='AddToCart',
        user_data=final_user_data,
        custom_data={
            'content_ids': content_ids or [],
            'value': value,
            'currency': currency,
        },
        event_source_url=request.build_absolute_uri()
    )

def fb_initiate_checkout(request, content_ids=None, value=None, currency='INR', user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='InitiateCheckout',
        user_data=final_user_data,
        custom_data={
            'content_ids': content_ids or [],
            'value': value,
            'currency': currency,
        },
        event_source_url=request.build_absolute_uri()
    )

def fb_purchase(request, content_ids=None, value=None, currency='INR', transaction_id=None, user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name='Purchase',
        user_data=final_user_data,
        custom_data={
            'content_ids': content_ids or [],
            'value': value,
            'currency': currency,
            'transaction_id': transaction_id,
        },
        event_source_url=request.build_absolute_uri()
    )

def fb_custom_event(request, event_name, custom_data=None, user_data=None):
    final_user_data = extract_user_data(request)
    if user_data:
        final_user_data.update(user_data)

    return send_event(
        event_name=event_name,
        user_data=final_user_data,
        custom_data=custom_data or {},
        event_source_url=request.build_absolute_uri()
    )

# Aliases for backward compatibility
track_add_to_cart = fb_add_to_cart
fb_lead_form = fb_lead_form_submission
