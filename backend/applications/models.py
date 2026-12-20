from django.db import models


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = 'APPLIED', 'Applied'
        ASSESSMENT = 'ASSESSMENT', 'Assessment'
        INTERVIEW = 'INTERVIEW', 'Interview'
        REJECTED = 'REJECTED', 'Rejected'
        OFFER = 'OFFER', 'Offer'

    class Source(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        MUSE = 'MUSE', 'Muse'
        AGENT = 'AGENT', 'AI agent'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='applications', db_index=True)
    company = models.CharField(max_length=255)
    role = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPLIED)
    applied_date = models.DateField()
    match_score = models.IntegerField(default=0, help_text="Match Score (0-100)")
    job_link = models.URLField(max_length=500, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Filled in by Muse's daily report (blank for manual entries)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL)
    external_key = models.CharField(max_length=600, blank=True, help_text="Dedupe key sent by Muse")
    location = models.CharField(max_length=255, blank=True)
    salary = models.CharField(max_length=120, blank=True)
    role_type = models.CharField(max_length=80, blank=True)
    confirmation = models.CharField(max_length=500, blank=True)

    # Company page + full posting (sent by AI agents, or added by the user)
    company_ref = models.ForeignKey(
        'companies.Company', on_delete=models.SET_NULL, null=True, blank=True, related_name='applications'
    )
    job_description = models.TextField(blank=True)
    agent_name = models.CharField(max_length=120, blank=True, help_text='Which AI agent reported this application')

    class Meta:
        ordering = ['-applied_date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['user', '-applied_date']),
            models.Index(fields=['company']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'external_key'],
                condition=~models.Q(external_key=''),
                name='uniq_application_external_key',
            ),
        ]

    def __str__(self):
        return f'{self.company} - {self.role} ({self.status})'
