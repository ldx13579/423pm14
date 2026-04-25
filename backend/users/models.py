from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('student', '学生'),
        ('employer', '用工方'),
        ('admin', '管理员'),
    )
    
    role = models.CharField('角色', max_length=20, choices=ROLE_CHOICES, default='student')
    phone = models.CharField('手机号', max_length=11, blank=True, null=True)
    avatar = models.ImageField('头像', upload_to='avatars/', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'
    
    def __str__(self):
        return f"{self.username} - {self.get_role_display()}"


class Major(models.Model):
    name = models.CharField('专业名称', max_length=100, unique=True)
    description = models.TextField('专业描述', blank=True, null=True)
    
    class Meta:
        verbose_name = '专业'
        verbose_name_plural = '专业'
    
    def __str__(self):
        return self.name


class Skill(models.Model):
    name = models.CharField('技能名称', max_length=50, unique=True)
    description = models.TextField('技能描述', blank=True, null=True)
    
    class Meta:
        verbose_name = '技能标签'
        verbose_name_plural = '技能标签'
    
    def __str__(self):
        return self.name


class StudentProfile(models.Model):
    GRADE_CHOICES = (
        ('freshman', '大一'),
        ('sophomore', '大二'),
        ('junior', '大三'),
        ('senior', '大四'),
        ('graduate', '研究生'),
    )
    
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='student_profile')
    student_id = models.CharField('学号', max_length=20, unique=True)
    major = models.ForeignKey(Major, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    grade = models.CharField('年级', max_length=20, choices=GRADE_CHOICES, blank=True, null=True)
    skills = models.ManyToManyField(Skill, related_name='students', blank=True)
    credit_score = models.IntegerField('信用积分', default=100)
    total_work_hours = models.FloatField('总工时', default=0.0)
    
    monday_available = models.BooleanField('周一可用', default=True)
    tuesday_available = models.BooleanField('周二可用', default=True)
    wednesday_available = models.BooleanField('周三可用', default=True)
    thursday_available = models.BooleanField('周四可用', default=True)
    friday_available = models.BooleanField('周五可用', default=True)
    saturday_available = models.BooleanField('周六可用', default=True)
    sunday_available = models.BooleanField('周日可用', default=True)
    
    available_start_time = models.TimeField('可用开始时间', default='08:00')
    available_end_time = models.TimeField('可用结束时间', default='22:00')
    
    class Meta:
        verbose_name = '学生资料'
        verbose_name_plural = '学生资料'
    
    def __str__(self):
        return f"{self.user.username} - 学生资料"
    
    def get_available_days(self):
        days = []
        if self.monday_available:
            days.append('周一')
        if self.tuesday_available:
            days.append('周二')
        if self.wednesday_available:
            days.append('周三')
        if self.thursday_available:
            days.append('周四')
        if self.friday_available:
            days.append('周五')
        if self.saturday_available:
            days.append('周六')
        if self.sunday_available:
            days.append('周日')
        return days


class EmployerProfile(models.Model):
    TYPE_CHOICES = (
        ('school', '校内部门'),
        ('external', '校外企业'),
    )
    
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='employer_profile')
    company_name = models.CharField('单位名称', max_length=100)
    company_type = models.CharField('单位类型', max_length=20, choices=TYPE_CHOICES, default='school')
    contact_person = models.CharField('联系人', max_length=50)
    contact_phone = models.CharField('联系电话', max_length=20)
    address = models.CharField('地址', max_length=200, blank=True, null=True)
    description = models.TextField('单位描述', blank=True, null=True)
    average_rating = models.FloatField('平均评分', default=0.0)
    rating_count = models.IntegerField('评分次数', default=0)
    
    class Meta:
        verbose_name = '用工方资料'
        verbose_name_plural = '用工方资料'
    
    def __str__(self):
        return self.company_name
