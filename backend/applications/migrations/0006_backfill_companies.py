"""Create a Company for every existing application and link them, so old applications show up in company search."""
import re

from django.db import migrations


def normalize(name):
    return re.sub(r'\s+', ' ', (name or '').strip().lower()).rstrip('.,')[:255]


def backfill(apps, schema_editor):
    Application = apps.get_model('applications', 'Application')
    Company = apps.get_model('companies', 'Company')
    cache = {}
    for app in Application.objects.filter(company_ref__isnull=True).only('id', 'user_id', 'company').iterator():
        key = normalize(app.company)
        if not key:
            continue
        cid = cache.get((app.user_id, key))
        if cid is None:
            company, _ = Company.objects.get_or_create(
                user_id=app.user_id, normalized_name=key, defaults={'name': app.company.strip()[:255]}
            )
            cid = cache[(app.user_id, key)] = company.id
        Application.objects.filter(pk=app.pk).update(company_ref_id=cid)


class Migration(migrations.Migration):
    dependencies = [
        ('applications', '0005_application_agent_name_application_company_ref_and_more'),
        ('companies', '0001_initial'),
    ]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
