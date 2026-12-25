"""Link Gmail updates that never matched an application (e.g. interviews for jobs Muse applied to
before JobAI started tracking) and move those applications to the right stage."""
from django.db import migrations


def relink(apps, schema_editor):
    from muse.ingest import relink_unmatched_emails

    Application = apps.get_model('applications', 'Application')
    MuseEmailUpdate = apps.get_model('muse', 'MuseEmailUpdate')
    User = apps.get_model('accounts', 'User')
    for user_id in MuseEmailUpdate.objects.filter(application__isnull=True).values_list('user_id', flat=True).distinct():
        relink_unmatched_emails(User.objects.get(pk=user_id), Application, MuseEmailUpdate)
    # Give the applications created above their company pages.
    import importlib
    importlib.import_module('applications.migrations.0006_backfill_companies').backfill(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [
        ('muse', '0001_initial'),
        ('applications', '0006_backfill_companies'),
    ]

    operations = [migrations.RunPython(relink, migrations.RunPython.noop)]
