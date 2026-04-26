from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta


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
    
    def get_time_slots(self):
        slots = list(self.available_time_slots.filter(is_active=True).order_by('day_of_week', 'start_time'))
        if slots:
            return slots
        
        default_slots = []
        day_map = {
            0: ('monday_available', '周一'),
            1: ('tuesday_available', '周二'),
            2: ('wednesday_available', '周三'),
            3: ('thursday_available', '周四'),
            4: ('friday_available', '周五'),
            5: ('saturday_available', '周六'),
            6: ('sunday_available', '周日'),
        }
        for day_idx, (field_name, day_name) in day_map.items():
            if getattr(self, field_name, True):
                default_slots.append({
                    'day_of_week': day_idx,
                    'day_name': day_name,
                    'start_time': self.available_start_time,
                    'end_time': self.available_end_time,
                })
        return default_slots


class AvailableTimeSlot(models.Model):
    DAY_CHOICES = (
        (0, '周一'),
        (1, '周二'),
        (2, '周三'),
        (3, '周四'),
        (4, '周五'),
        (5, '周六'),
        (6, '周日'),
    )
    
    student = models.ForeignKey(
        StudentProfile, 
        on_delete=models.CASCADE, 
        related_name='available_time_slots',
        verbose_name='学生'
    )
    
    day_of_week = models.IntegerField('星期', choices=DAY_CHOICES)
    start_time = models.TimeField('开始时间')
    end_time = models.TimeField('结束时间')
    
    is_active = models.BooleanField('是否启用', default=True)
    priority = models.IntegerField('优先级', default=0)
    notes = models.CharField('备注', max_length=100, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '可用时间段'
        verbose_name_plural = '可用时间段'
        ordering = ['day_of_week', 'start_time']
        unique_together = ['student', 'day_of_week', 'start_time', 'end_time']
    
    def __str__(self):
        return f"{self.get_day_of_week_display()} {self.start_time}-{self.end_time}"
    
    def duration_minutes(self):
        from datetime import datetime
        if self.start_time and self.end_time:
            start = datetime.combine(datetime.today(), self.start_time)
            end = datetime.combine(datetime.today(), self.end_time)
            return int((end - start).total_seconds() / 60)
        return 0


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
    
    is_blacklisted = models.BooleanField('是否在黑名单', default=False)
    blacklist_reason = models.TextField('黑名单原因', blank=True, null=True)
    blacklisted_at = models.DateTimeField('列入黑名单时间', blank=True, null=True)
    blacklist_expires_at = models.DateTimeField('黑名单过期时间', blank=True, null=True)
    bad_rating_count = models.IntegerField('差评次数', default=0)
    
    class Meta:
        verbose_name = '用工方资料'
        verbose_name_plural = '用工方资料'
    
    def __str__(self):
        return self.company_name
    
    def can_post_jobs(self):
        if self.is_blacklisted:
            if self.blacklist_expires_at and timezone.now() > self.blacklist_expires_at:
                self.is_blacklisted = False
                self.blacklist_reason = None
                self.blacklisted_at = None
                self.blacklist_expires_at = None
                self.save(update_fields=['is_blacklisted', 'blacklist_reason', 'blacklisted_at', 'blacklist_expires_at'])
                return True
            return False
        return True


class BlacklistRecord(models.Model):
    BLACKLIST_TYPE_CHOICES = (
        ('bad_rating', '多次差评'),
        ('payment_issue', '工资问题'),
        ('safety_violation', '安全违规'),
        ('fraud', '欺诈行为'),
        ('other', '其他'),
    )
    
    employer = models.ForeignKey(EmployerProfile, on_delete=models.CASCADE, related_name='blacklist_records')
    type = models.CharField('黑名单类型', max_length=30, choices=BLACKLIST_TYPE_CHOICES)
    reason = models.TextField('原因')
    
    trigger_rating_count = models.IntegerField('触发差评次数', default=0)
    related_evaluations = models.ManyToManyField('evaluations.Evaluation', related_name='blacklist_triggers', blank=True)
    
    is_active = models.BooleanField('是否生效', default=True)
    expires_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_blacklists')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    remarks = models.TextField('备注', blank=True, null=True)
    
    class Meta:
        verbose_name = '黑名单记录'
        verbose_name_plural = '黑名单记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.employer.company_name} - {self.get_type_display()}"


class SafetyTraining(models.Model):
    title = models.CharField('培训标题', max_length=200)
    description = models.TextField('培训描述')
    content = models.TextField('培训内容')
    
    version = models.CharField('版本号', max_length=20, default='1.0')
    is_active = models.BooleanField('是否启用', default=True)
    is_mandatory = models.BooleanField('是否必修', default=True)
    
    pass_score = models.IntegerField('及格分数', default=80)
    total_questions = models.IntegerField('题目数量', default=10)
    exam_duration_minutes = models.IntegerField('考试时长(分钟)', default=30)
    
    valid_days = models.IntegerField('有效天数', default=365)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '安全教育培训'
        verbose_name_plural = '安全教育培训'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} (v{self.version})"


class TrainingQuestion(models.Model):
    TYPE_CHOICES = (
        ('single', '单选题'),
        ('multiple', '多选题'),
        ('true_false', '判断题'),
    )
    
    training = models.ForeignKey(SafetyTraining, on_delete=models.CASCADE, related_name='questions')
    type = models.CharField('题目类型', max_length=20, choices=TYPE_CHOICES, default='single')
    question = models.TextField('题目内容')
    order = models.IntegerField('排序', default=0)
    
    options = models.JSONField('选项', default=list)
    correct_answer = models.JSONField('正确答案', default=list)
    explanation = models.TextField('答案解析', blank=True, null=True)
    
    is_active = models.BooleanField('是否启用', default=True)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '培训题目'
        verbose_name_plural = '培训题目'
        ordering = ['order', '-created_at']
    
    def __str__(self):
        return f"{self.training.title} - 第{self.order}题"


class StudentTraining(models.Model):
    STATUS_CHOICES = (
        ('not_started', '未开始'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('passed', '已通过'),
        ('failed', '未通过'),
        ('expired', '已过期'),
    )
    
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='trainings')
    training = models.ForeignKey(SafetyTraining, on_delete=models.CASCADE, related_name='student_trainings')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='not_started')
    
    progress_percent = models.IntegerField('学习进度(%)', default=0)
    last_studied_at = models.DateTimeField('最后学习时间', blank=True, null=True)
    
    passed_at = models.DateTimeField('通过时间', blank=True, null=True)
    expires_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    attempt_count = models.IntegerField('考试次数', default=0)
    best_score = models.IntegerField('最高分数', default=0)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '学生培训记录'
        verbose_name_plural = '学生培训记录'
        unique_together = ['student', 'training']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.training.title}"
    
    def is_valid(self):
        if self.status != 'passed':
            return False
        if self.expires_at and timezone.now() > self.expires_at:
            return False
        return True
    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        
        if not is_new:
            try:
                old_instance = StudentTraining.objects.get(pk=self.pk)
                old_status = old_instance.status
            except StudentTraining.DoesNotExist:
                pass
        
        is_first_pass = (
            self.status == 'passed' and
            (old_status is None or old_status != 'passed') and
            self.expires_at is None and
            self.training and self.training.valid_days > 0
        )
        
        if is_first_pass:
            self.expires_at = timezone.now() + timedelta(days=self.training.valid_days)
            self.passed_at = timezone.now()
        
        super().save(*args, **kwargs)


class ExamRecord(models.Model):
    STATUS_CHOICES = (
        ('in_progress', '进行中'),
        ('completed', '已完成'),
    )
    
    student_training = models.ForeignKey(StudentTraining, on_delete=models.CASCADE, related_name='exam_records')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='exam_records')
    training = models.ForeignKey(SafetyTraining, on_delete=models.CASCADE, related_name='exam_records')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='in_progress')
    
    questions = models.JSONField('题目列表', default=list)
    answers = models.JSONField('学生答案', default=dict)
    
    total_score = models.IntegerField('总分', default=100)
    score = models.IntegerField('得分', default=0)
    is_passed = models.BooleanField('是否通过', default=False)
    
    started_at = models.DateTimeField('开始时间', default=timezone.now)
    completed_at = models.DateTimeField('完成时间', blank=True, null=True)
    time_spent_seconds = models.IntegerField('用时(秒)', default=0)
    
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '考试记录'
        verbose_name_plural = '考试记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.user.username} - {self.training.title} - {self.score}分"
    
    @classmethod
    def create_with_question_snapshot(cls, student, training, student_training=None):
        """
        创建考试记录并保存题目快照（历史成绩不受后续修改影响）
        
        Args:
            student: StudentProfile 实例
            training: SafetyTraining 实例
            student_training: StudentTraining 实例（可选）
        
        Returns:
            ExamRecord: 新创建的考试记录
        """
        questions = training.questions.filter(is_active=True).order_by('order')
        
        questions_snapshot = []
        for q in questions:
            questions_snapshot.append({
                'id': q.id,
                'type': q.type,
                'question': q.question,
                'options': q.options,
                'correct_answer': q.correct_answer,
                'explanation': q.explanation,
                'order': q.order,
            })
        
        exam_record = cls.objects.create(
            student=student,
            training=training,
            student_training=student_training,
            questions=questions_snapshot,
            total_score=100,
            status='in_progress',
            started_at=timezone.now()
        )
        
        return exam_record
    
    def calculate_score(self):
        """
        使用快照中的题目计算分数，确保历史成绩不受后续题目修改影响
        """
        if not self.questions or not self.answers:
            return 0
        
        correct_count = 0
        total_questions = len(self.questions)
        
        for question_data in self.questions:
            q_id = question_data.get('id')
            correct_answer = question_data.get('correct_answer', [])
            student_answer = self.answers.get(str(q_id), [])
            
            if isinstance(student_answer, str):
                student_answer = [student_answer]
            if isinstance(correct_answer, str):
                correct_answer = [correct_answer]
            
            if sorted(student_answer) == sorted(correct_answer):
                correct_count += 1
        
        if total_questions > 0:
            self.score = int((correct_count / total_questions) * self.total_score)
        else:
            self.score = 0
        
        if self.training:
            self.is_passed = self.score >= self.training.pass_score
        else:
            self.is_passed = self.score >= 80
        
        self.status = 'completed'
        self.completed_at = timezone.now()
        
        if self.started_at:
            self.time_spent_seconds = int((self.completed_at - self.started_at).total_seconds())
        
        return self.score
    
    def get_question_at(self, index):
        """
        从快照中获取指定位置的题目
        """
        if 0 <= index < len(self.questions):
            return self.questions[index]
        return None
    
    def get_total_questions(self):
        """
        获取题目总数（从快照中）
        """
        return len(self.questions)
