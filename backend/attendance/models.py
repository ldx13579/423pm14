from django.db import models
from django.utils import timezone
from users.models import CustomUser, StudentProfile
from jobs.models import JobAssignment


class AttendanceRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', '待签到'),
        ('checked_in', '已签到'),
        ('checked_out', '已签退'),
        ('absent', '缺勤'),
        ('leave', '请假'),
    )
    
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='attendance_records')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='attendance_records')
    
    work_date = models.DateField('工作日期')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    check_in_time = models.DateTimeField('签到时间', blank=True, null=True)
    check_in_latitude = models.FloatField('签到纬度', blank=True, null=True)
    check_in_longitude = models.FloatField('签到经度', blank=True, null=True)
    check_in_location = models.CharField('签到地点', max_length=200, blank=True, null=True)
    
    check_out_time = models.DateTimeField('签退时间', blank=True, null=True)
    check_out_latitude = models.FloatField('签退纬度', blank=True, null=True)
    check_out_longitude = models.FloatField('签退经度', blank=True, null=True)
    check_out_location = models.CharField('签退地点', max_length=200, blank=True, null=True)
    
    actual_work_hours = models.FloatField('实际工时', default=0.0)
    overtime_hours = models.FloatField('加班工时', default=0.0)
    
    is_verified = models.BooleanField('已确认', default=False)
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_attendances')
    verified_at = models.DateTimeField('确认时间', blank=True, null=True)
    
    notes = models.TextField('备注', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '考勤记录'
        verbose_name_plural = '考勤记录'
        ordering = ['-work_date']
        unique_together = ['assignment', 'work_date']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.work_date}"
    
    def calculate_work_hours(self):
        if self.check_in_time and self.check_out_time:
            duration = self.check_out_time - self.check_in_time
            hours = duration.total_seconds() / 3600
            return round(hours, 2)
        return 0.0
    
    def save(self, *args, **kwargs):
        if self.check_in_time and self.check_out_time:
            self.actual_work_hours = self.calculate_work_hours()
        super().save(*args, **kwargs)


class LeaveRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', '待审批'),
        ('approved', '已批准'),
        ('rejected', '已拒绝'),
        ('cancelled', '已取消'),
    )
    
    LEAVE_TYPE_CHOICES = (
        ('personal', '事假'),
        ('sick', '病假'),
        ('other', '其他'),
    )
    
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='leave_requests')
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='leave_requests')
    
    leave_type = models.CharField('请假类型', max_length=20, choices=LEAVE_TYPE_CHOICES, default='personal')
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    start_time = models.TimeField('开始时间', default='00:00')
    end_time = models.TimeField('结束时间', default='23:59')
    
    total_hours = models.FloatField('总请假时长(小时)', default=0.0)
    reason = models.TextField('请假原因')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    needs_substitute = models.BooleanField('需要替班', default=False)
    substitute_found = models.BooleanField('已找到替班', default=False)
    substitute = models.ForeignKey(StudentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='substituted_leaves')
    
    processed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_leaves')
    processed_at = models.DateTimeField('处理时间', blank=True, null=True)
    reject_reason = models.TextField('拒绝原因', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '请假申请'
        verbose_name_plural = '请假申请'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.start_date} - {self.get_leave_type_display()}"


class SubstituteRequest(models.Model):
    STATUS_CHOICES = (
        ('open', '寻找替班中'),
        ('accepted', '已接受'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    )
    
    leave_request = models.OneToOneField(LeaveRequest, on_delete=models.CASCADE, related_name='substitute_request')
    student_in_need = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='substitute_needed')
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='substitute_requests')
    
    work_date = models.DateField('替班日期')
    start_time = models.TimeField('开始时间')
    end_time = models.TimeField('结束时间')
    
    description = models.TextField('替班说明', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='open')
    accepted_by = models.ForeignKey(StudentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='accepted_substitutes')
    accepted_at = models.DateTimeField('接受时间', blank=True, null=True)
    
    eligible_students = models.ManyToManyField(StudentProfile, related_name='eligible_substitutes', blank=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '替班申请'
        verbose_name_plural = '替班申请'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"替班申请: {self.student_in_need.user.username} - {self.work_date}"


class WorkSchedule(models.Model):
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='schedules')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='schedules')
    
    work_date = models.DateField('工作日期')
    start_time = models.TimeField('开始时间')
    end_time = models.TimeField('结束时间')
    
    is_leave = models.BooleanField('是否请假', default=False)
    is_substitute = models.BooleanField('是否替班', default=False)
    substitute_for = models.ForeignKey(StudentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='substituted_schedules')
    
    notes = models.CharField('备注', max_length=200, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '排班记录'
        verbose_name_plural = '排班记录'
        ordering = ['-work_date']
        unique_together = ['assignment', 'work_date']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.work_date} {self.start_time}-{self.end_time}"
