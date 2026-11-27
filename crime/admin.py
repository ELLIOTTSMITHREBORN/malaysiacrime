from django.contrib import admin

from .models import Crime


@admin.register(Crime)
class CrimeAdmin(admin.ModelAdmin):
    list_display = ('headline', 'date', 'location', 'author', 'updated_at')
    list_filter = ('date', 'updated_at')
    ordering = ('headline',)
    search_fields = ('headline', 'location', 'author')
    exclude = ('password',)
    readonly_fields = ('created_at', 'updated_at')
