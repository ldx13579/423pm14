from django.contrib import admin
from django.utils import timezone
from .models import Job, JobApplication, JobAssignment


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ['title', 'employer', 'job_type', 'hourly_wage', 'vacancies', 'filled_count', 'status', 'work_start_date', 'work_end_date', 'is_available_display']
    list_filter = ['job_type', 'status', 'work_start_date', 'employer']
    search_fields = ['title', 'description', 'employer__company_name', 'location']
    filter_horizontal = ['required_skills', 'preferred_majors']
    readonly_fields = ['filled_count']
    ordering = ['-created_at']
    date_hierarchy = 'work_start_date'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('employer', 'title', 'description', 'requirements', 'job_type')
        }),
        ('地点信息', {
            'fields': ('location', 'address', 'latitude', 'longitude')
        }),
        ('时间信息', {
            'fields': ('work_start_date', 'work_end_date', 'daily_start_time', 'daily_end_time')
        }),
        ('工作天数', {
            'fields': (
                'monday_work', 'tuesday_work', 'wednesday_work',
                'thursday_work', 'friday_work', 'saturday_work', 'sunday_work'
            )
        }),
        ('招聘信息', {
            'fields': ('hourly_wage', 'required_skills', 'preferred_majors', 'vacancies', 'filled_count', 'application_deadline')
        }),
        ('状态信息', {
            'fields': ('status',)
        }),
    )
    
    def is_available_display(self, obj):
        return obj.is_available()
    is_available_display.boolean = True
    is_available_display.short_description = '是否可申请'
    
    actions = ['open_jobs', 'close_jobs', 'mark_as_filled']
    
    def open_jobs(self, request, queryset):
        queryset.update(status='open')
        self.message_user(request, f"已将 {queryset.count()} 个岗位设为招聘中")
    open_jobs.short_description = '将选中的岗位设为招聘中'
    
    def close_jobs(self, request, queryset):
        queryset.update(status='closed')
        self.message_user(request, f"已将 {queryset.count()} 个岗位设为已结束")
    close_jobs.short_description = '将选中的岗位设为已结束'
    
    def mark_as_filled(self, request, queryset):
        queryset.update(status='filled')
        self.message_user(request, f"已将 {queryset.count()} 个岗位设为已招满")
    mark_as_filled.short_description = '将选中的岗位设为已招满'


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ['student', 'job', 'status', 'priority_score', 'applied_at', 'processed_at']
    list_filter = ['status', 'applied_at', 'processed_at']
    search_fields = ['student__user__username', 'job__title', 'job__employer__company_name']
    readonly_fields = ['priority_score']
    ordering = ['-applied_at']
    date_hierarchy = 'applied_at'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('job', 'student', 'priority_score')
        }),
        ('状态信息', {
            'fields': ('status', 'processed_at', 'processed_by')
        }),
    )
    
    actions = ['approve_applications', 'reject_applications', 'cancel_applications']
    
    def approve_applications(self, request, queryset):
        updated = 0
        for app in queryset.filter(status='pending'):
            job = app.job
            if job.filled_count < job.vacancies:
                app.status = 'approved'
                app.processed_at = timezone.now()
                app.processed_by = request.user
                app.save()
                
                job.filled_count += 1
                if job.filled_count >= job.vacancies:
                    job.status = 'filled'
                job.save()
                
                JobAssignment.objects.create(
                    job=job,
                    student=app.student,
                    application=app,
                    start_date=job.work_start_date,
                    status='active'
                )
                updated += 1
        self.message_user(request, f"已批准 {updated} 个申请")
    approve_applications.short_description = '批准选中的申请'
    
    def reject_applications(self, request, queryset):
        count = queryset.filter(status='pending').update(
            status='rejected',
            processed_at=timezone.now(),
            processed_by=request.user
        )
        self.message_user(request, f"已拒绝 {count} 个申请")
    reject_applications.short_description = '拒绝选中的申请'
    
    def cancel_applications(self, request, queryset):
        count = queryset.filter(status='pending').update(status='cancelled')
        self.message_user(request, f"已取消 {count} 个申请")
    cancel_applications.short_description = '取消选中的申请'


@admin.register(JobAssignment)
class JobAssignmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'job', 'status', 'actual_work_hours', 'start_date', 'end_date', 'created_at', 'completed_at']
    list_filter = ['status', 'start_date', 'created_at']
    search_fields = ['student__user__username', 'job__title', 'job__employer__company_name']
    readonly_fields = ['actual_work_hours']
    ordering = ['-created_at']
    date_hierarchy = 'start_date'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('job', 'student', 'application')
        }),
        ('时间信息', {
            'fields': ('start_date', 'end_date', 'completed_at')
        }),
        ('状态信息', {
            'fields': ('status', 'actual_work_hours')
        }),
    )
    
    actions = ['complete_assignments', 'cancel_assignments']
    
    def complete_assignments(self, request, queryset):
        count = queryset.filter(status='active').update(
            status='completed',
            completed_at=timezone.now()
        )
        self.message_user(request, f"已完成 {count} 个岗位分配")
    complete_assignments.short_description = '完成选中的岗位分配'
    
    def cancel_assignments(self, request, queryset):
        count = queryset.filter(status='active').update(status='cancelled')
        self.message_user(request, f"已取消 {count} 个岗位分配")
    cancel_assignments.short_description = '取消选中的岗位分配'
