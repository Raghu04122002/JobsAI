from django.db import models


class Company(models.Model):
    """A company the user has applied to. One row per user per company name.

    Details are filled in by AI agents (company_details in their reports) or by
    the user. Applications link here through Application.company_ref.
    """
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='companies')
    name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255, help_text='Lowercase name used to match applications')

    website = models.URLField(max_length=500, blank=True)
    careers_url = models.URLField(max_length=500, blank=True)
    linkedin_url = models.URLField(max_length=500, blank=True)
    logo_url = models.URLField(max_length=500, blank=True)
    industry = models.CharField(max_length=120, blank=True)
    size = models.CharField(max_length=80, blank=True, help_text='e.g. 51-200 employees')
    headquarters = models.CharField(max_length=255, blank=True)
    founded = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['user', 'normalized_name'], name='uniq_company_per_user'),
        ]
        indexes = [models.Index(fields=['user', 'name'])]

    def __str__(self):
        return self.name
