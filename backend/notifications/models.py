from django.db import models
from django.utils import timezone
from users.models import CustomUser, StudentProfile, EmployerProfile
from jobs.models import Job, JobApplication, JobAssignment
from attendance.models import LeaveRequest, SubstituteRequest
from payroll.models import PayrollRecord


class Notification(models.Model):
    TYPE_CHOICES = (
        ('system', '系统通知'),
        ('job', '岗位通知'),
        ('application', '申请通知'),
        ('attendance', '考勤通知'),
        ('payroll', '工资通知'),
        ('evaluation', '评价通知'),
        ('leave', '请假通知'),
        ('substitute', '替班通知'),
    )
    
    PRIORITY_CHOICES = (
        ('low', '低'),
        ('normal', '普通'),
        ('high', '高'),
        ('urgent', '紧急'),
    )
    
    type = models.CharField('通知类型', max_length=20, choices=TYPE_CHOICES, default='system')
    priority = models.CharField('优先级', max_length=20, choices=PRIORITY_CHOICES, default='normal')
    
    recipient = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='sent_notifications')
    
    title = models.CharField('标题', max_length=200)
    content = models.TextField('内容')
    
    is_read = models.BooleanField('已读', default=False)
    read_at = models.DateTimeField('阅读时间', blank=True, null=True)
    
    related_job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    related_application = models.ForeignKey(JobApplication, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    related_assignment = models.ForeignKey(JobAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    related_leave = models.ForeignKey(LeaveRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    related_substitute = models.ForeignKey(SubstituteRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    related_payroll = models.ForeignKey(PayrollRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')
    
    action_url = models.CharField('操作链接', max_length=500, blank=True, null=True)
    action_text = models.CharField('操作按钮文字', max_length=50, blank=True, null=True)
    
    expires_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '通知'
        verbose_name_plural = '通知'
        ordering = ['-created_at', '-priority']
    
    def __str__(self):
        return f"{self.recipient.username} - {self.title}"
    
    def mark_as_read(self):
        self.is_read = True
        self.read_at = timezone.now()
        self.save()


class NotificationTemplate(models.Model):
    TYPE_CHOICES = Notification.TYPE_CHOICES
    
    name = models.CharField('模板名称', max_length=100, unique=True)
    type = models.CharField('通知类型', max_length=20, choices=TYPE_CHOICES, default='system')
    
    title_template = models.CharField('标题模板', max_length=200)
    content_template = models.TextField('内容模板')
    
    is_active = models.BooleanField('是否启用', default=True)
    
    variables = models.JSONField('可用变量', default=dict, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '通知模板'
        verbose_name_plural = '通知模板'
    
    def __str__(self):
        return f"{self.name} ({self.get_type_display()})"


class NotificationSettings(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='notification_settings')
    
    email_enabled = models.BooleanField('邮件通知', default=True)
    push_enabled = models.BooleanField('推送通知', default=True)
    sms_enabled = models.BooleanField('短信通知', default=False)
    
    notify_job_match = models.BooleanField('岗位匹配通知', default=True)
    notify_application = models.BooleanField('申请状态通知', default=True)
    notify_attendance = models.BooleanField('考勤提醒', default=True)
    notify_payroll = models.BooleanField('工资通知', default=True)
    notify_evaluation = models.BooleanField('评价提醒', default=True)
    notify_leave = models.BooleanField('请假审批通知', default=True)
    notify_substitute = models.BooleanField('替班需求通知', default=True)
    
    do_not_disturb_start = models.TimeField('免打扰开始时间', default='22:00')
    do_not_disturb_end = models.TimeField('免打扰结束时间', default='08:00')
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '通知设置'
        verbose_name_plural = '通知设置'
    
    def __str__(self):
        return f"{self.user.username} - 通知设置"


class SystemAnnouncement(models.Model):
    PRIORITY_CHOICES = (
        ('normal', '普通'),
        ('important', '重要'),
        ('urgent', '紧急'),
    )
    
    title = models.CharField('公告标题', max_length=200)
    content = models.TextField('公告内容')
    
    priority = models.CharField('优先级', max_length=20, choices=PRIORITY_CHOICES, default='normal')
    
    is_active = models.BooleanField('是否显示', default=True)
    publish_at = models.DateTimeField('发布时间', default=timezone.now)
    expires_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    target_roles = models.JSONField('目标角色', default=list, blank=True, null=True)
    
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_announcements')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '系统公告'
        verbose_name_plural = '系统公告'
        ordering = ['-publish_at', '-priority']
    
    def __str__(self):
        return self.title
