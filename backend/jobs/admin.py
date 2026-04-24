from django.contrib import admin
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.contrib import messages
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
    
    actions = ['open_jobs', 'close_jobs', 'mark_as_filled', 'handle_pending_applications']
    
    def open_jobs(self, request, queryset):
        with transaction.atomic():
            jobs = list(queryset.select_for_update())
            count = 0
            for job in jobs:
                if job.status != 'open':
                    old_status = job.status
                    job.status = 'open'
                    job.save(update_fields=['status'])
                    self.log_job_status_change(request, job, old_status, 'open')
                    count += 1
            self.message_user(request, f"已将 {count} 个岗位设为招聘中")
    open_jobs.short_description = '将选中的岗位设为招聘中'
    
    def close_jobs(self, request, queryset):
        with transaction.atomic():
            jobs = list(queryset.select_for_update())
            count = 0
            for job in jobs:
                if job.status not in ['closed', 'filled']:
                    old_status = job.status
                    job.status = 'closed'
                    job.save(update_fields=['status'])
                    
                    pending_count = JobApplication.objects.filter(job=job, status='pending').update(
                        status='rejected',
                        processed_at=timezone.now()
                    )
                    
                    self.log_job_status_change(request, job, old_status, 'closed')
                    count += 1
                    if pending_count > 0:
                        self.message_user(request, f"岗位 '{job.title}' 已拒绝 {pending_count} 个待处理申请", level=messages.INFO)
            self.message_user(request, f"已将 {count} 个岗位设为已结束")
    close_jobs.short_description = '将选中的岗位设为已结束（自动拒绝待处理申请）'
    
    @transaction.atomic
    def mark_as_filled(self, request, queryset):
        jobs = list(queryset.select_for_update())
        count = 0
        total_processed = 0
        
        for job in jobs:
            if job.status != 'filled':
                old_status = job.status
                job.status = 'filled'
                job.save(update_fields=['status'])
                
                pending_apps = list(JobApplication.objects.filter(
                    job=job, 
                    status='pending'
                ).select_for_update())
                
                for app in pending_apps:
                    app.status = 'rejected'
                    app.processed_at = timezone.now()
                    app.save(update_fields=['status', 'processed_at'])
                    total_processed += 1
                
                approved_without_assignment = JobApplication.objects.filter(
                    job=job,
                    status='approved'
                ).exclude(assignment__isnull=False)
                
                for app in approved_without_assignment:
                    if not JobAssignment.objects.filter(application=app).exists():
                        JobAssignment.objects.create(
                            job=job,
                            student=app.student,
                            application=app,
                            start_date=job.work_start_date,
                            status='active'
                        )
                        total_processed += 1
                
                actual_filled = JobAssignment.objects.filter(job=job, status='active').count()
                if job.filled_count != actual_filled:
                    job.filled_count = actual_filled
                    job.save(update_fields=['filled_count'])
                
                self.log_job_status_change(request, job, old_status, 'filled')
                count += 1
        
        self.message_user(request, f"已将 {count} 个岗位设为已招满，处理了 {total_processed} 个相关申请/分配")
    mark_as_filled.short_description = '将选中的岗位设为已招满（自动处理申请和分配）'
    
    @transaction.atomic
    def handle_pending_applications(self, request, queryset):
        total_approved = 0
        total_rejected = 0
        
        for job in queryset.select_for_update():
            available_slots = job.vacancies - job.filled_count
            if available_slots <= 0:
                continue
            
            pending_apps = list(JobApplication.objects.filter(
                job=job,
                status='pending'
            ).select_for_update().order_by('-priority_score', 'applied_at'))
            
            apps_to_approve = pending_apps[:available_slots]
            apps_to_reject = pending_apps[available_slots:]
            
            for app in apps_to_approve:
                success = self._approve_single_application(request, app, job)
                if success:
                    total_approved += 1
            
            for app in apps_to_reject:
                app.status = 'rejected'
                app.processed_at = timezone.now()
                app.save(update_fields=['status', 'processed_at'])
                total_rejected += 1
        
        self.message_user(request, f"自动处理完成：批准 {total_approved} 个，拒绝 {total_rejected} 个")
    handle_pending_applications.short_description = '自动处理待处理申请（按优先级审批）'
    
    def _approve_single_application(self, request, application, job):
        if application.status != 'pending':
            return False
        
        if job.filled_count >= job.vacancies:
            return False
        
        application.status = 'approved'
        application.processed_at = timezone.now()
        application.processed_by = request.user
        application.save(update_fields=['status', 'processed_at', 'processed_by'])
        
        Job.objects.filter(pk=job.pk).update(
            filled_count=F('filled_count') + 1
        )
        
        Job.objects.filter(
            pk=job.pk,
            filled_count__gte=F('vacancies')
        ).update(status='filled')
        
        JobAssignment.objects.get_or_create(
            application=application,
            defaults={
                'job': job,
                'student': application.student,
                'start_date': job.work_start_date,
                'status': 'active'
            }
        )
        
        return True
    
    def log_job_status_change(self, request, job, old_status, new_status):
        pass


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
    
    @transaction.atomic
    def approve_applications(self, request, queryset):
        pending_apps = list(queryset.filter(
            status='pending'
        ).select_related('job', 'student').select_for_update())
        
        if not pending_apps:
            self.message_user(request, "没有可批准的待处理申请")
            return
        
        job_ids = list(set(app.job_id for app in pending_apps))
        jobs = {
            j.pk: j for j in 
            Job.objects.filter(pk__in=job_ids).select_for_update()
        }
        
        approved_count = 0
        skipped_count = 0
        errors = []
        
        for app in pending_apps:
            job = jobs.get(app.job_id)
            if not job:
                continue
            
            if job.filled_count >= job.vacancies:
                skipped_count += 1
                continue
            
            try:
                app.status = 'approved'
                app.processed_at = timezone.now()
                app.processed_by = request.user
                app.save(update_fields=['status', 'processed_at', 'processed_by'])
                
                Job.objects.filter(pk=job.pk).update(
                    filled_count=F('filled_count') + 1
                )
                
                filled = Job.objects.filter(pk=job.pk).values_list('filled_count', flat=True)[0]
                if filled >= job.vacancies:
                    Job.objects.filter(pk=job.pk).update(status='filled')
                    job.status = 'filled'
                
                JobAssignment.objects.create(
                    job=job,
                    student=app.student,
                    application=app,
                    start_date=job.work_start_date,
                    status='active'
                )
                
                approved_count += 1
                job.filled_count += 1
                
            except Exception as e:
                errors.append(f"申请 {app.pk} 处理失败: {str(e)}")
        
        msg_parts = [f"已批准 {approved_count} 个申请"]
        if skipped_count > 0:
            msg_parts.append(f"跳过 {skipped_count} 个（岗位已满）")
        if errors:
            for err in errors:
                self.message_user(request, err, level=messages.ERROR)
        
        self.message_user(request, "，".join(msg_parts))
    approve_applications.short_description = '批量批准申请（事务保护+并发安全）'
    
    @transaction.atomic
    def reject_applications(self, request, queryset):
        pending_apps = list(queryset.filter(
            status='pending'
        ).select_for_update())
        
        if not pending_apps:
            self.message_user(request, "没有可拒绝的待处理申请")
            return
        
        now = timezone.now()
        app_ids = [app.pk for app in pending_apps]
        
        for app in pending_apps:
            app.status = 'rejected'
            app.processed_at = now
            app.processed_by = request.user
            app.save(update_fields=['status', 'processed_at', 'processed_by'])
        
        self.message_user(request, f"已拒绝 {len(app_ids)} 个申请")
    reject_applications.short_description = '批量拒绝申请（事务保护）'
    
    @transaction.atomic
    def cancel_applications(self, request, queryset):
        pending_apps = list(queryset.filter(
            status='pending'
        ).select_for_update())
        
        if not pending_apps:
            self.message_user(request, "没有可取消的待处理申请")
            return
        
        app_ids = [app.pk for app in pending_apps]
        
        for app in pending_apps:
            app.status = 'cancelled'
            app.save(update_fields=['status'])
        
        self.message_user(request, f"已取消 {len(app_ids)} 个申请")
    cancel_applications.short_description = '批量取消申请（事务保护）'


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
    
    @transaction.atomic
    def complete_assignments(self, request, queryset):
        active_assignments = list(queryset.filter(
            status='active'
        ).select_related('job').select_for_update())
        
        if not active_assignments:
            self.message_user(request, "没有可完成的进行中分配")
            return
        
        now = timezone.now()
        for assignment in active_assignments:
            assignment.status = 'completed'
            assignment.completed_at = now
            assignment.end_date = now.date()
            assignment.save(update_fields=['status', 'completed_at', 'end_date'])
        
        self.message_user(request, f"已完成 {len(active_assignments)} 个岗位分配")
    complete_assignments.short_description = '批量完成岗位分配（事务保护）'
    
    @transaction.atomic
    def cancel_assignments(self, request, queryset):
        active_assignments = list(queryset.filter(
            status='active'
        ).select_related('job').select_for_update())
        
        if not active_assignments:
            self.message_user(request, "没有可取消的进行中分配")
            return
        
        for assignment in active_assignments:
            assignment.status = 'cancelled'
            assignment.save(update_fields=['status'])
            
            if assignment.job:
                Job.objects.filter(pk=assignment.job.pk).update(
                    filled_count=F('filled_count') - 1,
                    status='open'
                )
        
        self.message_user(request, f"已取消 {len(active_assignments)} 个岗位分配，岗位已重新开放")
    cancel_assignments.short_description = '批量取消岗位分配（事务保护+同步更新岗位）'
