from django.db import models
from django.utils import timezone
from users.models import CustomUser, StudentProfile, EmployerProfile
from jobs.models import JobAssignment
from attendance.models import AttendanceRecord


class PayrollPeriod(models.Model):
    STATUS_CHOICES = (
        ('open', '进行中'),
        ('calculating', '计算中'),
        ('reviewing', '审核中'),
        ('approved', '已批准'),
        ('paid', '已发放'),
        ('closed', '已关闭'),
    )
    
    year = models.IntegerField('年份')
    month = models.IntegerField('月份')
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='open')
    
    total_records = models.IntegerField('总记录数', default=0)
    total_hours = models.FloatField('总工时', default=0.0)
    total_amount = models.DecimalField('总金额', max_digits=12, decimal_places=2, default=0)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '工资结算周期'
        verbose_name_plural = '工资结算周期'
        ordering = ['-year', '-month']
        unique_together = ['year', 'month']
    
    def __str__(self):
        return f"{self.year}年{self.month}月工资结算"


class PayrollRecord(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('reviewing', '审核中'),
        ('approved', '已批准'),
        ('paid', '已发放'),
        ('rejected', '已拒绝'),
    )
    
    period = models.ForeignKey(PayrollPeriod, on_delete=models.CASCADE, related_name='records')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='payroll_records')
    assignment = models.ForeignKey(JobAssignment, on_delete=models.SET_NULL, null=True, blank=True, related_name='payroll_records')
    
    employer = models.ForeignKey(EmployerProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='payroll_records')
    job_title = models.CharField('岗位名称', max_length=100)
    
    regular_hours = models.FloatField('正常工时', default=0.0)
    overtime_hours = models.FloatField('加班工时', default=0.0)
    total_hours = models.FloatField('总工时', default=0.0)
    
    hourly_wage = models.DecimalField('时薪', max_digits=10, decimal_places=2, default=0)
    overtime_rate = models.DecimalField('加班倍率', max_digits=5, decimal_places=2, default=1.5)
    
    regular_pay = models.DecimalField('正常工资', max_digits=10, decimal_places=2, default=0)
    overtime_pay = models.DecimalField('加班工资', max_digits=10, decimal_places=2, default=0)
    bonus = models.DecimalField('奖金', max_digits=10, decimal_places=2, default=0)
    total_deductions = models.DecimalField('扣款总额', max_digits=10, decimal_places=2, default=0)
    total_pay = models.DecimalField('实发工资', max_digits=10, decimal_places=2, default=0)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    notes = models.TextField('备注', blank=True, null=True)
    
    attendance_records = models.ManyToManyField(AttendanceRecord, related_name='payroll_records', blank=True)
    
    reviewed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_payrolls')
    reviewed_at = models.DateTimeField('审核时间', blank=True, null=True)
    
    paid_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='paid_payrolls')
    paid_at = models.DateTimeField('发放时间', blank=True, null=True)
    payment_method = models.CharField('发放方式', max_length=50, blank=True, null=True)
    transaction_id = models.CharField('交易单号', max_length=100, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '工资记录'
        verbose_name_plural = '工资记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.period} - {self.total_pay}元"
    
    def calculate_total(self):
        self.regular_pay = self.hourly_wage * self.regular_hours
        self.overtime_pay = self.hourly_wage * self.overtime_rate * self.overtime_hours
        self.total_pay = self.regular_pay + self.overtime_pay + self.bonus - self.total_deductions
        return self.total_pay
    
    def save(self, *args, **kwargs):
        self.total_hours = self.regular_hours + self.overtime_hours
        self.calculate_total()
        super().save(*args, **kwargs)


class TimeSheet(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('approved', '已批准'),
        ('rejected', '已拒绝'),
    )
    
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='time_sheets')
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='time_sheets')
    
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    
    total_regular_hours = models.FloatField('正常工时小计', default=0.0)
    total_overtime_hours = models.FloatField('加班工时小计', default=0.0)
    total_hours = models.FloatField('总工时', default=0.0)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    notes = models.TextField('备注', blank=True, null=True)
    
    submitted_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='submitted_time_sheets')
    submitted_at = models.DateTimeField('提交时间', blank=True, null=True)
    
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_time_sheets')
    approved_at = models.DateTimeField('批准时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '工时汇总表'
        verbose_name_plural = '工时汇总表'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.start_date} 至 {self.end_date}"


class TimeSheetDetail(models.Model):
    time_sheet = models.ForeignKey(TimeSheet, on_delete=models.CASCADE, related_name='details')
    attendance = models.ForeignKey(AttendanceRecord, on_delete=models.CASCADE, related_name='time_sheet_details')
    
    work_date = models.DateField('工作日期')
    regular_hours = models.FloatField('正常工时', default=0.0)
    overtime_hours = models.FloatField('加班工时', default=0.0)
    notes = models.CharField('备注', max_length=200, blank=True, null=True)
    
    class Meta:
        verbose_name = '工时汇总详情'
        verbose_name_plural = '工时汇总详情'
        ordering = ['work_date']
    
    def __str__(self):
        return f"{self.time_sheet} - {self.work_date}"


class Deduction(models.Model):
    TYPE_CHOICES = (
        ('late', '迟到扣款'),
        ('early_leave', '早退扣款'),
        ('absent', '缺勤扣款'),
        ('damage', '损坏赔偿'),
        ('other', '其他扣款'),
    )
    
    payroll_record = models.ForeignKey(PayrollRecord, on_delete=models.CASCADE, related_name='deductions')
    type = models.CharField('扣款类型', max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField('扣款金额', max_digits=10, decimal_places=2)
    reason = models.TextField('扣款原因', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '扣款记录'
        verbose_name_plural = '扣款记录'
    
    def __str__(self):
        return f"{self.get_type_display()} - {self.amount}元"


class Bonus(models.Model):
    TYPE_CHOICES = (
        ('performance', '绩效奖金'),
        ('attendance', '全勤奖金'),
        ('overtime', '加班补贴'),
        ('other', '其他奖金'),
    )
    
    payroll_record = models.ForeignKey(PayrollRecord, on_delete=models.CASCADE, related_name='bonuses')
    type = models.CharField('奖金类型', max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField('奖金金额', max_digits=10, decimal_places=2)
    reason = models.TextField('奖金原因', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '奖金记录'
        verbose_name_plural = '奖金记录'
    
    def __str__(self):
        return f"{self.get_type_display()} - {self.amount}元"
