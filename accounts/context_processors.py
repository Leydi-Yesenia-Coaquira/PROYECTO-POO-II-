def user_profile(request):
    return {'user_profile': request.user if request.user.is_authenticated else None}


def store_settings(request):
    from .models import StoreSettings
    try:
        settings = StoreSettings.load()
    except Exception:
        settings = None
    return {'store_settings': settings}
