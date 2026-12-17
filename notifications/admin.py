from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'short_message', 'delivered_via', 'is_read', 'created_at')
    list_filter = ('delivered_via', 'is_read')
    search_fields = ('user__username', 'user__phone_number', 'message')

    def short_message(self, obj):
        return obj.message[:60]
