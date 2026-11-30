from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    AnimalCategory,
    AnimalReport,
    Barangay,
    CaseStatus,
    ReportPhoto,
    RescueCase,
    User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ('email', 'full_name', 'role', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff')
    ordering = ('email',)
    search_fields = ('email', 'full_name')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal information', {'fields': ('full_name', 'contact_number')}),
        ('Role and permissions', {'fields': ('role', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_created')}),
    )
    readonly_fields = ('date_created',)
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'full_name', 'role', 'password1', 'password2'),
        }),
    )


@admin.register(AnimalCategory)
class AnimalCategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)


@admin.register(Barangay)
class BarangayAdmin(admin.ModelAdmin):
    list_display = ('name',)


@admin.register(CaseStatus)
class CaseStatusAdmin(admin.ModelAdmin):
    list_display = ('name', 'sequence_no')


@admin.register(AnimalReport)
class AnimalReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'reporter', 'category', 'barangay', 'animal_condition', 'reported_at')
    list_filter = ('category', 'barangay', 'animal_condition')
    search_fields = ('reporter__email', 'breed', 'description', 'location_detail')


@admin.register(ReportPhoto)
class ReportPhotoAdmin(admin.ModelAdmin):
    list_display = ('id', 'report', 'uploaded_at')


@admin.register(RescueCase)
class RescueCaseAdmin(admin.ModelAdmin):
    list_display = ('id', 'report', 'status', 'handler', 'created_at', 'updated_at')
    list_filter = ('status',)
