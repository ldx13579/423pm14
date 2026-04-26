from django.db import models
from django.utils import timezone
from users.models import CustomUser, StudentProfile
from jobs.models import JobAssignment
from datetime import timedelta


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


class AttendanceAlert(models.Model):
    ALERT_TYPE_CHOICES = (
        ('excessive_hours', '工时过长'),
        ('time_conflict', '时段冲突'),
        ('missing_checkout', '未签退'),
        ('early_checkout', '提前签退'),
        ('late_checkin', '迟到'),
        ('geographic_anomaly', '地点异常'),
        ('other', '其他异常'),
    )
    
    SEVERITY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '紧急'),
    )
    
    STATUS_CHOICES = (
        ('new', '新发现'),
        ('reviewing', '复核中'),
        ('confirmed', '已确认'),
        ('resolved', '已处理'),
        ('dismissed', '已忽略'),
    )
    
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='attendance_alerts')
    assignment = models.ForeignKey(JobAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='attendance_alerts')
    attendance_record = models.ForeignKey(AttendanceRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name='alerts')
    
    alert_type = models.CharField('异常类型', max_length=30, choices=ALERT_TYPE_CHOICES)
    severity = models.CharField('严重程度', max_length=20, choices=SEVERITY_CHOICES, default='medium')
    status = models.CharField('处理状态', max_length=20, choices=STATUS_CHOICES, default='new')
    
    work_date = models.DateField('工作日期')
    start_time = models.TimeField('开始时间', blank=True, null=True)
    end_time = models.TimeField('结束时间', blank=True, null=True)
    
    actual_hours = models.FloatField('实际工时', default=0.0)
    expected_hours = models.FloatField('预期工时', default=0.0)
    threshold_hours = models.FloatField('阈值(小时)', default=8.0)
    
    conflict_with = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='conflicts')
    conflict_assignment = models.ForeignKey(JobAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='conflict_alerts')
    
    location_anomaly = models.BooleanField('地点异常', default=False)
    expected_location = models.CharField('预期地点', max_length=200, blank=True, null=True)
    actual_location = models.CharField('实际地点', max_length=200, blank=True, null=True)
    
    description = models.TextField('异常描述')
    suggestion = models.TextField('处理建议', blank=True, null=True)
    
    reviewed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_alerts')
    reviewed_at = models.DateTimeField('复核时间', blank=True, null=True)
    review_notes = models.TextField('复核备注', blank=True, null=True)
    
    resolved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_alerts')
    resolved_at = models.DateTimeField('处理时间', blank=True, null=True)
    resolution_notes = models.TextField('处理备注', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '考勤异常预警'
        verbose_name_plural = '考勤异常预警'
        ordering = ['-created_at', '-severity']
        indexes = [
            models.Index(fields=['student', 'status', 'alert_type']),
            models.Index(fields=['work_date']),
        ]
    
    def __str__(self):
        return f"{self.student.user.username} - {self.get_alert_type_display()} - {self.work_date}"
    
    @classmethod
    def check_excessive_hours(cls, attendance_record, threshold=8.0):
        if attendance_record.actual_work_hours > threshold:
            alert = cls.objects.create(
                student=attendance_record.student,
                assignment=attendance_record.assignment,
                attendance_record=attendance_record,
                alert_type='excessive_hours',
                severity='high' if attendance_record.actual_work_hours > 12 else 'medium',
                work_date=attendance_record.work_date,
                start_time=attendance_record.check_in_time.time() if attendance_record.check_in_time else None,
                end_time=attendance_record.check_out_time.time() if attendance_record.check_out_time else None,
                actual_hours=attendance_record.actual_work_hours,
                expected_hours=8.0,
                threshold_hours=threshold,
                description=f"工时过长：实际工作{attendance_record.actual_work_hours}小时，超过阈值{threshold}小时"
            )
            return alert
        return None
    
    @classmethod
    def check_time_conflict(cls, student, work_date, new_start, new_end, assignment):
        from datetime import datetime
        
        existing_records = AttendanceRecord.objects.filter(
            student=student,
            work_date=work_date,
            status__in=['checked_in', 'checked_out']
        ).exclude(assignment=assignment)
        
        conflicts = []
        for record in existing_records:
            if record.check_in_time and record.check_out_time:
                rec_start = record.check_in_time.time()
                rec_end = record.check_out_time.time()
                
                has_overlap = not (new_end <= rec_start or new_start >= rec_end)
                if has_overlap:
                    conflicts.append(record)
        
        if conflicts:
            conflict_record = conflicts[0]
            alert = cls.objects.create(
                student=student,
                assignment=assignment,
                alert_type='time_conflict',
                severity='high',
                work_date=work_date,
                start_time=new_start,
                end_time=new_end,
                conflict_assignment=conflict_record.assignment,
                description=f"时段冲突：{work_date} {new_start}-{new_end} 与已有记录冲突",
                suggestion=f"冲突时段：{conflict_record.check_in_time.time() if conflict_record.check_in_time else ''} - {conflict_record.check_out_time.time() if conflict_record.check_out_time else ''}"
            )
            return alert
        return None
    
    @classmethod
    def check_daily_limit(cls, student, work_date):
        day_records = AttendanceRecord.objects.filter(
            student=student,
            work_date=work_date,
            status__in=['checked_in', 'checked_out']
        )
        
        total_hours = sum(r.actual_work_hours for r in day_records)
        
        if total_hours > 12:
            alert = cls.objects.create(
                student=student,
                alert_type='excessive_hours',
                severity='critical',
                work_date=work_date,
                actual_hours=total_hours,
                threshold_hours=12.0,
                description=f"单日总工时过长：{total_hours}小时，超过12小时限制"
            )
            return alert
        return None


class AlertRule(models.Model):
    RULE_TYPE_CHOICES = (
        ('daily_hours_limit', '单日工时上限'),
        ('continuous_days_limit', '连续工作天数上限'),
        ('min_break_hours', '最小休息时长'),
        ('geofence_radius', '地理围栏半径'),
    )
    
    rule_type = models.CharField('规则类型', max_length=30, choices=RULE_TYPE_CHOICES, unique=True)
    name = models.CharField('规则名称', max_length=100)
    description = models.TextField('规则描述', blank=True, null=True)
    
    threshold_value = models.FloatField('阈值', default=0.0)
    threshold_unit = models.CharField('单位', max_length=20, default='小时')
    
    severity = models.CharField('严重程度', max_length=20, choices=AttendanceAlert.SEVERITY_CHOICES, default='medium')
    
    is_active = models.BooleanField('是否启用', default=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '预警规则'
        verbose_name_plural = '预警规则'
        ordering = ['rule_type']
    
    def __str__(self):
        return f"{self.name} - {self.threshold_value}{self.threshold_unit}"
    
    @classmethod
    def get_threshold(cls, rule_type, default=0.0):
        try:
            rule = cls.objects.get(rule_type=rule_type, is_active=True)
            return rule.threshold_value
        except cls.DoesNotExist:
            return default
