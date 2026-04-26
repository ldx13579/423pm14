from django.db import models
from django.db.models import F
from django.utils import timezone
from users.models import CustomUser, Major, Skill, EmployerProfile, StudentProfile


class Job(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('open', '招聘中'),
        ('filled', '已招满'),
        ('closed', '已结束'),
    )
    
    TYPE_CHOICES = (
        ('school', '校内岗位'),
        ('external', '校外岗位'),
    )
    
    employer = models.ForeignKey(EmployerProfile, on_delete=models.CASCADE, related_name='jobs')
    title = models.CharField('岗位名称', max_length=100)
    description = models.TextField('岗位描述')
    requirements = models.TextField('岗位要求', blank=True, null=True)
    
    job_type = models.CharField('岗位类型', max_length=20, choices=TYPE_CHOICES, default='school')
    location = models.CharField('工作地点', max_length=200)
    address = models.CharField('详细地址', max_length=200, blank=True, null=True)
    latitude = models.FloatField('纬度', blank=True, null=True)
    longitude = models.FloatField('经度', blank=True, null=True)
    
    hourly_wage = models.DecimalField('时薪', max_digits=10, decimal_places=2, default=0)
    required_skills = models.ManyToManyField(Skill, related_name='jobs', blank=True)
    preferred_majors = models.ManyToManyField(Major, related_name='jobs', blank=True)
    
    work_start_date = models.DateField('工作开始日期')
    work_end_date = models.DateField('工作结束日期')
    daily_start_time = models.TimeField('每日开始时间')
    daily_end_time = models.TimeField('每日结束时间')
    
    monday_work = models.BooleanField('周一工作', default=True)
    tuesday_work = models.BooleanField('周二工作', default=True)
    wednesday_work = models.BooleanField('周三工作', default=True)
    thursday_work = models.BooleanField('周四工作', default=True)
    friday_work = models.BooleanField('周五工作', default=True)
    saturday_work = models.BooleanField('周六工作', default=True)
    sunday_work = models.BooleanField('周日工作', default=True)
    
    vacancies = models.IntegerField('招聘人数', default=1)
    filled_count = models.IntegerField('已招人数', default=0)
    
    view_count = models.IntegerField('浏览量', default=0)
    application_count = models.IntegerField('申请人数', default=0)
    popularity_score = models.FloatField('热度分数', default=0.0)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='open')
    application_deadline = models.DateTimeField('报名截止时间')
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '岗位'
        verbose_name_plural = '岗位'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.employer.company_name}"
    
    def get_work_days(self):
        days = []
        if self.monday_work:
            days.append('周一')
        if self.tuesday_work:
            days.append('周二')
        if self.wednesday_work:
            days.append('周三')
        if self.thursday_work:
            days.append('周四')
        if self.friday_work:
            days.append('周五')
        if self.saturday_work:
            days.append('周六')
        if self.sunday_work:
            days.append('周日')
        return days
    
    def is_available(self):
        now = timezone.now()
        return (
            self.status == 'open' and
            self.filled_count < self.vacancies and
            now < self.application_deadline
        )


class JobApplication(models.Model):
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('approved', '已通过'),
        ('rejected', '已拒绝'),
        ('cancelled', '已取消'),
    )
    
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='applications')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    priority_score = models.FloatField('优先级分数', default=0.0)
    
    applied_at = models.DateTimeField('申请时间', auto_now_add=True)
    processed_at = models.DateTimeField('处理时间', blank=True, null=True)
    processed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_applications')
    
    class Meta:
        verbose_name = '岗位申请'
        verbose_name_plural = '岗位申请'
        ordering = ['-applied_at']
        unique_together = ['job', 'student']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.job.title}"
    
    def calculate_priority_score(self):
        score = 0.0
        
        score += self.student.credit_score * 0.5
        
        job_skills = set(self.job.required_skills.values_list('id', flat=True))
        student_skills = set(self.student.skills.values_list('id', flat=True))
        matching_skills = job_skills & student_skills
        score += len(matching_skills) * 10
        
        job_majors = set(self.job.preferred_majors.values_list('id', flat=True))
        if self.student.major and self.student.major.id in job_majors:
            score += 20
        
        hours_score = min(self.student.total_work_hours, 100)
        score += hours_score * 0.2
        
        return score
    
    def save(self, *args, **kwargs):
        if self.pk is None:
            self.priority_score = self.calculate_priority_score()
        super().save(*args, **kwargs)


class JobAssignment(models.Model):
    STATUS_CHOICES = (
        ('active', '进行中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    )
    
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='assignments')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='assignments')
    application = models.OneToOneField(JobApplication, on_delete=models.SET_NULL, null=True, blank=True, related_name='assignment')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='active')
    actual_work_hours = models.FloatField('实际工时', default=0.0)
    
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    completed_at = models.DateTimeField('完成时间', blank=True, null=True)
    
    class Meta:
        verbose_name = '岗位分配'
        verbose_name_plural = '岗位分配'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.job.title}"


class JobViewLog(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='view_logs')
    student = models.ForeignKey(StudentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='job_view_logs')
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.CharField('IP地址', max_length=50, blank=True, null=True)
    user_agent = models.CharField('用户代理', max_length=500, blank=True, null=True)
    view_duration = models.IntegerField('浏览时长(秒)', default=0)
    
    created_at = models.DateTimeField('浏览时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '岗位浏览记录'
        verbose_name_plural = '岗位浏览记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['job', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.job.title} - {self.created_at}"
