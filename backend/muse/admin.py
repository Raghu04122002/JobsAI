from django.contrib import admin

from .models import MuseBlockedItem, MuseEmailUpdate, MuseRun, MuseSkillGap

admin.site.register(MuseRun)
admin.site.register(MuseEmailUpdate)
admin.site.register(MuseBlockedItem)
admin.site.register(MuseSkillGap)
