from django.contrib import admin

from .models import SavedSearch, SearchAlert

admin.site.register([SavedSearch, SearchAlert])