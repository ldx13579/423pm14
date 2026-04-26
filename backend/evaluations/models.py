from django.db import models
from django.db import transaction
from django.utils import timezone
from users.models import CustomUser, StudentProfile, EmployerProfile
from jobs.models import JobAssignment


class Evaluation(models.Model):
    TYPE_CHOICES = (
        ('student_to_employer', '学生评价用工方'),
        ('employer_to_student', '用工方评价学生'),
    )
    
    RATING_CHOICES = [
        (1, '1星 - 非常差'),
        (2, '2星 - 较差'),
        (3, '3星 - 一般'),
        (4, '4星 - 较好'),
        (5, '5星 - 非常好'),
    ]
    
    type = models.CharField('评价类型', max_length=30, choices=TYPE_CHOICES)
    assignment = models.ForeignKey(JobAssignment, on_delete=models.CASCADE, related_name='evaluations')
    
    evaluator = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='given_evaluations')
    evaluated = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='received_evaluations')
    
    rating = models.IntegerField('评分', choices=RATING_CHOICES, default=3)
    comment = models.TextField('评价内容', blank=True, null=True)
    
    is_anonymous = models.BooleanField('匿名评价', default=False)
    
    created_at = models.DateTimeField('评价时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '评价记录'
        verbose_name_plural = '评价记录'
        ordering = ['-created_at']
        unique_together = ['assignment', 'type']
    
    def __str__(self):
        return f"{self.evaluator.username} -> {self.evaluated.username} ({self.rating}星)"
    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        if is_new:
            self.update_average_rating()
    
    def update_average_rating(self):
        if self.type == 'student_to_employer':
            try:
                employer_profile = EmployerProfile.objects.get(user=self.evaluated)
                evaluations = Evaluation.objects.filter(
                    evaluated=self.evaluated,
                    type='student_to_employer'
                )
                count = evaluations.count()
                if count > 0:
                    total = sum(e.rating for e in evaluations)
                    employer_profile.average_rating = round(total / count, 2)
                    employer_profile.rating_count = count
                    
                    if self.rating <= 2:
                        employer_profile.bad_rating_count += 1
                    
                    employer_profile.save()
                    
                    if self.rating <= 2:
                        from jobs.signals import should_blacklist_employer, blacklist_employer
                        
                        should_blacklist, reason = should_blacklist_employer(employer_profile)
                        if should_blacklist:
                            blacklist_employer(
                                employer_profile,
                                reason=reason,
                                trigger_type='bad_rating',
                                trigger_count=employer_profile.bad_rating_count
                            )
                    
            except EmployerProfile.DoesNotExist:
                pass
        elif self.type == 'employer_to_student':
            try:
                student_profile = StudentProfile.objects.get(user=self.evaluated)
                evaluations = Evaluation.objects.filter(
                    evaluated=self.evaluated,
                    type='employer_to_student'
                )
                count = evaluations.count()
                if count > 0:
                    total = sum(e.rating for e in evaluations)
                    avg_rating = round(total / count, 2)
                    score_adjustment = int((avg_rating - 3) * 2)
                    student_profile.credit_score = max(0, min(150, student_profile.credit_score + score_adjustment))
                    student_profile.save()
            except StudentProfile.DoesNotExist:
                pass


class EvaluationCriteria(models.Model):
    name = models.CharField('评价指标名称', max_length=100)
    description = models.TextField('指标描述', blank=True, null=True)
    type = models.CharField('适用类型', max_length=30, choices=Evaluation.TYPE_CHOICES)
    is_active = models.BooleanField('是否启用', default=True)
    weight = models.FloatField('权重', default=1.0)
    
    class Meta:
        verbose_name = '评价指标'
        verbose_name_plural = '评价指标'
        ordering = ['type', 'weight']
    
    def __str__(self):
        return f"{self.name} ({self.get_type_display()})"


class EvaluationDetail(models.Model):
    evaluation = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name='details')
    criteria = models.ForeignKey(EvaluationCriteria, on_delete=models.CASCADE, related_name='details')
    rating = models.IntegerField('评分', choices=Evaluation.RATING_CHOICES)
    comment = models.TextField('详细评价', blank=True, null=True)
    
    class Meta:
        verbose_name = '评价详情'
        verbose_name_plural = '评价详情'
        unique_together = ['evaluation', 'criteria']
    
    def __str__(self):
        return f"{self.evaluation} - {self.criteria.name}: {self.rating}星"
