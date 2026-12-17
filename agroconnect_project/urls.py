# agroconnect_project/urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns
from django.utils.translation import gettext_lazy as _

# Non-translated URL patterns
# agroconnect_project/urls.py
urlpatterns = [
    # This is critical for language switching to work
    path('i18n/', include('django.conf.urls.i18n')),
    # Place API paths outside of i18n patterns
    path('api/', include('api.urls')),
]

# Translated URL patterns
urlpatterns += i18n_patterns(
    path(_('admin/'), admin.site.urls),
    path('', include('frontend.urls')),
    path('chat/', include('chatbot.urls', namespace='chatbot')),
    path('notifications/', include('notifications.urls', namespace='notifications')),
    prefix_default_language=True  # Keep language prefix for consistency
)

# Serve media files
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
elif not getattr(settings, 'USE_CLOUDINARY', False):
    # static() is a no-op when DEBUG is False, so serve uploaded photos explicitly
    # (small demo deployment without Cloudinary).
    from django.urls import re_path
    from django.views.static import serve
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]