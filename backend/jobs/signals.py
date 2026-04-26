from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver
from django.utils import timezone
from django.db import transaction
from django.db.models import F

from .models import Job, JobApplication, JobAssignment, JobViewLog


@receiver(pre_save, sender=JobApplication)
def job_application_pre_save(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = JobApplication.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
        except JobApplication.DoesNotExist:
            instance._old_status = None
    else:
        instance._old_status = None


@receiver(post_save, sender=JobApplication)
def job_application_post_save(sender, instance, created, **kwargs):
    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status
    
    if created:
        Job.objects.filter(pk=instance.job_id).update(
            application_count=F('application_count') + 1
        )
        update_job_popularity(instance.job_id)
    
    if old_status == new_status:
        return
    
    if new_status == 'approved':
        handle_application_approved(instance)
    elif new_status == 'rejected':
        handle_application_rejected(instance)
    elif new_status == 'cancelled':
        handle_application_cancelled(instance)


def handle_application_approved(application):
    with transaction.atomic():
        job = Job.objects.select_for_update().get(pk=application.job_id)
        
        if job.filled_count >= job.vacancies:
            return
        
        Job.objects.filter(pk=job.pk).update(
            filled_count=F('filled_count') + 1
        )
        
        JobAssignment.objects.get_or_create(
            application=application,
            defaults={
                'job': job,
                'student': application.student,
                'start_date': job.work_start_date,
                'status': 'active'
            }
        )
        
        if application.processed_at is None:
            application.processed_at = timezone.now()
            JobApplication.objects.filter(pk=application.pk).update(
                processed_at=application.processed_at
            )
        
        updated_count = Job.objects.filter(
            pk=job.pk,
            filled_count__gte=F('vacancies')
        ).update(status='filled')
        
        if updated_count > 0:
            JobApplication.objects.filter(
                job=job,
                status='pending'
            ).update(
                status='rejected',
                processed_at=timezone.now()
            )


def handle_application_rejected(application):
    if application.processed_at is None:
        application.processed_at = timezone.now()
        JobApplication.objects.filter(pk=application.pk).update(
            processed_at=application.processed_at
        )


def handle_application_cancelled(application):
    pass


@receiver(post_save, sender=JobAssignment)
def job_assignment_post_save(sender, instance, created, **kwargs):
    if created:
        handle_assignment_created(instance)


def handle_assignment_created(assignment):
    student = assignment.student
    if student:
        student.total_work_hours = float(student.total_work_hours or 0)
        student.save(update_fields=['total_work_hours'])


@receiver(pre_save, sender=Job)
def job_pre_save(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = Job.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
            instance._old_filled_count = old_instance.filled_count
        except Job.DoesNotExist:
            instance._old_status = None
            instance._old_filled_count = 0
    else:
        instance._old_status = None
        instance._old_filled_count = 0


@receiver(post_save, sender=Job)
def job_post_save(sender, instance, created, **kwargs):
    if created:
        return
    
    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status
    
    if old_status == new_status:
        return
    
    if new_status == 'filled':
        handle_job_marked_as_filled(instance)
    elif new_status == 'closed':
        handle_job_marked_as_closed(instance)
    elif old_status in ['filled', 'closed'] and new_status == 'open':
        handle_job_reopened(instance)


def handle_job_marked_as_filled(job):
    with transaction.atomic():
        pending_apps = JobApplication.objects.select_for_update().filter(
            job=job,
            status='pending'
        )
        now = timezone.now()
        for app in pending_apps:
            app.status = 'rejected'
            app.processed_at = now
            app.save(update_fields=['status', 'processed_at'])
        
        approved_without_assignment = JobApplication.objects.filter(
            job=job,
            status='approved'
        ).exclude(assignment__isnull=False)
        
        for app in approved_without_assignment:
            JobAssignment.objects.get_or_create(
                application=app,
                defaults={
                    'job': job,
                    'student': app.student,
                    'start_date': job.work_start_date,
                    'status': 'active'
                }
            )
        
        actual_filled = JobAssignment.objects.filter(job=job, status='active').count()
        Job.objects.filter(pk=job.pk).update(filled_count=actual_filled)


def handle_job_marked_as_closed(job):
    with transaction.atomic():
        pending_apps = JobApplication.objects.select_for_update().filter(
            job=job,
            status='pending'
        )
        now = timezone.now()
        for app in pending_apps:
            app.status = 'rejected'
            app.processed_at = now
            app.save(update_fields=['status', 'processed_at'])


def handle_job_reopened(job):
    pass


@receiver(post_save, sender=JobViewLog)
def job_view_log_post_save(sender, instance, created, **kwargs):
    if created:
        Job.objects.filter(pk=instance.job_id).update(
            view_count=F('view_count') + 1
        )
        update_job_popularity(instance.job_id)


def update_job_popularity(job_id):
    try:
        job = Job.objects.get(pk=job_id)
        view_score = job.view_count * 0.3
        application_score = job.application_count * 0.5
        days_since_created = max(1, (timezone.now().date() - job.created_at.date()).days)
        recency_factor = 1.0 / (days_since_created ** 0.1)
        popularity_score = (view_score + application_score) * recency_factor
        job.popularity_score = round(popularity_score, 2)
        job.save(update_fields=['popularity_score'])
    except Job.DoesNotExist:
        pass


def should_blacklist_employer(employer, threshold=3):
    """
    检查用工方是否应该被列入黑名单（只检查，不保存）
    
    Returns:
        tuple: (should_blacklist, reason)
    """
    if employer.is_blacklisted:
        return False, "已在黑名单中"
    
    if employer.bad_rating_count >= threshold:
        reason = f"累计{employer.bad_rating_count}次差评，达到黑名单阈值{threshold}"
        return True, reason
    
    return False, None


def blacklist_employer(employer, reason=None, days=30, trigger_type='bad_rating', trigger_count=0):
    """
    将用工方列入黑名单（独立方法，供定时任务或手动调用）
    
    Args:
        employer: EmployerProfile 实例
        reason: 黑名单原因
        days: 黑名单天数
        trigger_type: 触发类型
        trigger_count: 触发计数
    """
    from users.models import BlacklistRecord
    
    if employer.is_blacklisted:
        return False, "用工方已在黑名单中"
    
    with transaction.atomic():
        employer.is_blacklisted = True
        employer.blacklist_reason = reason or f"累计{trigger_count}次差评，自动列入黑名单"
        employer.blacklisted_at = timezone.now()
        employer.blacklist_expires_at = timezone.now() + timezone.timedelta(days=days)
        employer.save(update_fields=[
            'is_blacklisted', 'blacklist_reason', 
            'blacklisted_at', 'blacklist_expires_at'
        ])
        
        BlacklistRecord.objects.create(
            employer=employer,
            type=trigger_type,
            reason=employer.blacklist_reason,
            trigger_rating_count=trigger_count,
            is_active=True,
            expires_at=employer.blacklist_expires_at
        )
        
        closed_count = Job.objects.filter(
            employer=employer,
            status='open'
        ).update(status='closed')
        
        return True, f"成功将用工方列入黑名单，关闭了 {closed_count} 个岗位"


def run_blacklist_check(threshold=3):
    """
    运行黑名单检查（供定时任务调用）
    
    遍历所有不在黑名单但差评次数达到阈值的用工方，执行黑名单操作
    """
    from users.models import EmployerProfile
    
    results = {
        'checked': 0,
        'blacklisted': 0,
        'errors': []
    }
    
    employers = EmployerProfile.objects.filter(
        is_blacklisted=False,
        bad_rating_count__gte=threshold
    )
    
    results['checked'] = employers.count()
    
    for employer in employers:
        try:
            success, message = blacklist_employer(
                employer,
                trigger_count=employer.bad_rating_count
            )
            if success:
                results['blacklisted'] += 1
            else:
                results['errors'].append(f"{employer.company_name}: {message}")
        except Exception as e:
            results['errors'].append(f"{employer.company_name}: {str(e)}")
    
    return results


def unblacklist_employer(employer, reason=None):
    """
    解除用工方黑名单
    
    Args:
        employer: EmployerProfile 实例
        reason: 解除原因
    """
    from users.models import BlacklistRecord
    
    if not employer.is_blacklisted:
        return False, "用工方不在黑名单中"
    
    with transaction.atomic():
        employer.is_blacklisted = False
        employer.blacklist_reason = reason or "手动解除黑名单"
        employer.save(update_fields=['is_blacklisted', 'blacklist_reason'])
        
        BlacklistRecord.objects.filter(
            employer=employer,
            is_active=True
        ).update(is_active=False)
        
        return True, "已解除黑名单"


def check_student_training_requirement(student):
    from users.models import StudentTraining, SafetyTraining
    
    mandatory_trainings = SafetyTraining.objects.filter(
        is_active=True,
        is_mandatory=True
    )
    
    for training in mandatory_trainings:
        try:
            student_training = StudentTraining.objects.get(
                student=student,
                training=training
            )
            if not student_training.is_valid():
                return False, f"培训《{training.title}》已过期或未通过"
        except StudentTraining.DoesNotExist:
            return False, f"未完成必修培训《{training.title}》"
    
    return True, None
