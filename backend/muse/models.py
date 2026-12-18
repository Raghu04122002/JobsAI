"""Data that Muse (the daily auto-apply agent) reports to JobAI.

Applications themselves go into applications.Application (source=MUSE) so the
existing dashboard numbers and Applications page include them. Everything else
from the daily report lives here.
"""
from django.db import models


class MuseRun(models.Model):
    """One daily report from Muse. Re-sending the same run_date updates it."""
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='muse_runs')
    run_date = models.DateField()
    received_at = models.DateTimeField(auto_now=True)

    # Headline numbers exactly as Muse reports them
    applied_today = models.PositiveIntegerField(default=0)
    total_submitted = models.PositiveIntegerField(default=0)
    total_rejected = models.PositiveIntegerField(default=0)
    open_assessments = models.PositiveIntegerField(default=0)

    # [{"reason": str, "count": int, "examples": [str, ...]}]
    skipped = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['-run_date']
        constraints = [models.UniqueConstraint(fields=['user', 'run_date'], name='uniq_muse_run_per_day')]

    def __str__(self):
        return f'Muse run {self.run_date} ({self.applied_today} applied)'


class MuseEmailUpdate(models.Model):
    """Something Muse found in Gmail: interview invite, recruiter reply, etc."""

    class Kind(models.TextChoices):
        INTERVIEW = 'interview', 'Interview invite'
        RECRUITER_REPLY = 'recruiter_reply', 'Recruiter reply'
        ASSESSMENT = 'assessment', 'Assessment'
        REJECTION = 'rejection', 'Rejection'
        CONFIRMATION = 'confirmation', 'Confirmation'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='muse_email_updates')
    run = models.ForeignKey(MuseRun, on_delete=models.SET_NULL, null=True, blank=True, related_name='email_updates')
    application = models.ForeignKey(
        'applications.Application', on_delete=models.SET_NULL, null=True, blank=True, related_name='muse_email_updates'
    )
    message_id = models.CharField(max_length=255, help_text='Gmail message id, used to avoid duplicates')
    kind = models.CharField(max_length=20, choices=Kind.choices)
    company = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=500, blank=True)
    summary = models.TextField(blank=True)
    deadline = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-received_at', '-created_at']
        constraints = [models.UniqueConstraint(fields=['user', 'message_id'], name='uniq_muse_email_message')]


class MuseBlockedItem(models.Model):
    """An application Muse couldn't finish and needs Raghu for."""

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        RESOLVED = 'resolved', 'Resolved'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='muse_blocked_items')
    key = models.CharField(max_length=600)
    company = models.CharField(max_length=255)
    role = models.CharField(max_length=255)
    job_link = models.URLField(max_length=500, blank=True)
    reason = models.CharField(max_length=500, blank=True)
    action_needed = models.TextField(blank=True, help_text='The exact step needed from the user')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    attempts = models.PositiveIntegerField(default=1)
    first_seen = models.DateField()
    last_seen = models.DateField()
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['status', '-last_seen']
        constraints = [models.UniqueConstraint(fields=['user', 'key'], name='uniq_muse_blocked_key')]


class MuseSkillGap(models.Model):
    """A skill employers keep asking for that Raghu doesn't have yet."""
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='muse_skill_gaps')
    skill = models.CharField(max_length=120)
    mentions = models.PositiveIntegerField(default=0)
    suggestion = models.TextField(blank=True, help_text='Project or certification to close the gap')
    last_seen = models.DateField()

    class Meta:
        ordering = ['-mentions', 'skill']
        constraints = [models.UniqueConstraint(fields=['user', 'skill'], name='uniq_muse_skill_gap')]


class MuseResumeExample(models.Model):
    """One of the tailored resumes Muse attaches to a daily report.

    Stored in the database because Render's disk is wiped on every deploy.
    """
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='muse_resume_examples')
    run = models.ForeignKey(MuseRun, on_delete=models.CASCADE, related_name='resume_examples')
    company = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=255, blank=True)
    filename = models.CharField(max_length=255)
    pdf = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
