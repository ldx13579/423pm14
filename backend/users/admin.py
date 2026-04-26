from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Major, Skill, StudentProfile, EmployerProfile


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'phone', 'is_active', 'is_staff', 'created_at']
    list_filter = ['role', 'is_active', 'is_staff', 'created_at']
    search_fields = ['username', 'email', 'phone']
    ordering = ['-created_at']
    
    fieldsets = UserAdmin.fieldsets + (
        ('额外信息', {
            'fields': ('role', 'phone', 'avatar')
        }),
    )
    
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('额外信息', {
            'fields': ('role', 'phone', 'avatar')
        }),
    )


@admin.register(Major)
class MajorAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name']
    ordering = ['name']


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name']
    ordering = ['name']


class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'student_id', 'major', 'grade', 'credit_score', 'total_work_hours']
    list_filter = ['grade', 'major']
    search_fields = ['user__username', 'student_id']
    filter_horizontal = ['skills']
    readonly_fields = ['credit_score', 'total_work_hours']
    ordering = ['-user__created_at']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('user', 'student_id', 'major', 'grade')
        }),
        ('技能与信用', {
            'fields': ('skills', 'credit_score', 'total_work_hours')
        }),
        ('空闲时间', {
            'fields': (
                'monday_available', 'tuesday_available', 'wednesday_available',
                'thursday_available', 'friday_available', 'saturday_available', 'sunday_available',
                'available_start_time', 'available_end_time'
            )
        }),
    )


admin.site.register(StudentProfile, StudentProfileAdmin)


class EmployerProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'company_name', 'company_type', 'contact_person', 'contact_phone', 'average_rating', 'rating_count']
    list_filter = ['company_type']
    search_fields = ['user__username', 'company_name', 'contact_person']
    readonly_fields = ['average_rating', 'rating_count']
    ordering = ['-user__created_at']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('user', 'company_name', 'company_type', 'description')
        }),
        ('联系方式', {
            'fields': ('contact_person', 'contact_phone', 'address')
        }),
        ('评分信息', {
            'fields': ('average_rating', 'rating_count')
        }),
    )


admin.site.register(EmployerProfile, EmployerProfileAdmin)
