from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import (
    CaseIDCounter,
    CaseVariableValue,
    Collection,
    Construct,
    Note,
    ResearchCase,
    SavedSearch,
    Tag,
    Theme,
    ValidationRecord,
    VariableDefinition,
)

admin.site.register(Theme)
admin.site.register(Construct)
admin.site.register(Tag)
admin.site.register(Collection)
admin.site.register(VariableDefinition)
admin.site.register(CaseVariableValue)
admin.site.register(Note)
admin.site.register(ValidationRecord)
admin.site.register(SavedSearch)
admin.site.register(CaseIDCounter)
admin.site.register(ResearchCase, SimpleHistoryAdmin)
