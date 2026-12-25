"""Save one validated Muse daily report. Safe to call again with the same report."""
import base64
import binascii
import re

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from applications.models import Application
from companies.services import attach_company, get_or_create_company

from .models import MuseBlockedItem, MuseEmailUpdate, MuseResumeExample, MuseRun, MuseSkillGap

MAX_PDF_BYTES = 3 * 1024 * 1024
_RealApplication = Application

# Which application status an email moves it to. Never moves an application backwards.
EMAIL_TO_STATUS = {
    MuseEmailUpdate.Kind.ASSESSMENT: Application.Status.ASSESSMENT,
    MuseEmailUpdate.Kind.INTERVIEW: Application.Status.INTERVIEW,
    MuseEmailUpdate.Kind.REJECTION: Application.Status.REJECTED,
}
STATUS_RANK = {
    Application.Status.APPLIED: 0,
    Application.Status.ASSESSMENT: 1,
    Application.Status.INTERVIEW: 2,
    Application.Status.REJECTED: 3,
    Application.Status.OFFER: 4,
}


def job_key(company: str, role: str, job_url: str = '', location: str = '') -> str:
    if job_url:
        return job_url.strip()[:600]
    return f'{company.strip()}|{role.strip()}|{location.strip()}'.lower()[:600]


_SUFFIXES = {'inc', 'llc', 'ltd', 'corp', 'corporation', 'co', 'company', 'plc', 'gmbh', 'lp', 'llp'}


def _norm(text: str) -> str:
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).split())


def _norm_company(name: str) -> str:
    words = _norm(name).split()
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    return ' '.join(words)


def _find_application(user, company, role, job_url, Application=Application):
    """Match an email to an application: by job link, then by company name (ignoring case,
    punctuation and Inc/LLC), picking the closest role when there are several there."""
    qs = Application.objects.filter(user=user)
    if job_url:
        app = qs.filter(external_key=job_url.strip()).first() or qs.filter(job_link=job_url.strip()).first()
        if app:
            return app
    target = _norm_company(company)
    if not target:
        return None
    first_word = target.split()[0]
    candidates = [a for a in qs.filter(company__icontains=first_word).order_by('-applied_date', '-id')
                  if _norm_company(a.company) == target]
    if not candidates:
        return None
    role_n = _norm(role)
    if role_n:
        for a in candidates:
            if _norm(a.role) == role_n:
                return a
        want = set(role_n.split())
        scored = [(len(want & set(_norm(a.role).split())) / max(len(want), 1), a) for a in candidates]
        best_score, best = max(scored, key=lambda x: x[0])
        if best_score >= 0.5:
            return best
    return candidates[0]  # most recent application at that company


def _apply_email(user, email, run_date, Application=Application):
    """Link one email to its application, creating the application if the email moves it to a
    stage (interview, assessment, rejection) and Muse never reported it. Returns the application."""
    app = _find_application(user, email.company, email.role, '', Application)
    new_status = EMAIL_TO_STATUS.get(email.kind)
    if app is None and new_status and email.company.strip():
        day = email.received_at.date() if email.received_at else run_date
        app = Application.objects.create(
            user=user, company=email.company.strip()[:255], role=(email.role.strip() or 'Unknown role')[:255],
            status=new_status, source='MUSE', applied_date=day,
            external_key=f'email:{_norm_company(email.company)}|{_norm(email.role)}'[:600],
            notes='Added from a Gmail update. Muse did not report the original application.',
        )
        if Application is _RealApplication:
            attach_company(app)
    if app and new_status and STATUS_RANK[new_status] > STATUS_RANK.get(app.status, 0):
        app.status = new_status
        app.save(update_fields=['status'])
    return app


def relink_unmatched_emails(user, Application=Application, MuseEmailUpdate=MuseEmailUpdate):
    """Give every email that has no application one, oldest first. Safe to run again."""
    fixed = 0
    for email in MuseEmailUpdate.objects.filter(user=user, application__isnull=True).order_by('received_at', 'id'):
        app = _apply_email(user, email, email.created_at.date(), Application)
        if app:
            email.application = app
            email.save(update_fields=['application'])
            fixed += 1
    return fixed


def _decode_pdf(item):
    try:
        data = base64.b64decode(item['pdf_base64'], validate=True)
    except (binascii.Error, ValueError):
        raise ValidationError({'resume_examples': f"{item['filename']}: pdf_base64 is not valid base64."})
    if len(data) > MAX_PDF_BYTES:
        raise ValidationError({'resume_examples': f"{item['filename']}: PDF is larger than 3 MB."})
    if not data.startswith(b'%PDF'):
        raise ValidationError({'resume_examples': f"{item['filename']}: file is not a PDF."})
    return data


@transaction.atomic
def save_report(user, data) -> dict:
    run_date = data['run_date']
    summary = data['summary']

    # Decode PDFs first so a bad file rejects the whole report before anything is written.
    pdfs = [(item, _decode_pdf(item)) for item in data['resume_examples']]

    run, _ = MuseRun.objects.update_or_create(
        user=user, run_date=run_date,
        defaults={**summary, 'skipped': data['skipped']},
    )

    created = updated = 0
    for a in data['applications']:
        key = job_key(a['company'], a['role'], a['job_url'], a['location'])
        fields = {
            'company': a['company'], 'role': a['role'], 'location': a['location'], 'salary': a['salary'],
            'role_type': a['role_type'], 'job_link': a['job_url'], 'confirmation': a['confirmation'],
            'match_score': a['match_score'], 'job_description': a['job_description'],
        }
        company = get_or_create_company(user, a['company'], a['company_details'])
        app, was_created = Application.objects.get_or_create(
            user=user, external_key=key,
            defaults={**fields, 'source': Application.Source.MUSE, 'company_ref': company,
                      'applied_date': a['applied_date'] or run_date},
        )
        if was_created:
            created += 1
        else:
            if company:
                app.company_ref = company
            # Refresh details but keep status, which emails and the user control.
            for k, v in fields.items():
                if v not in ('', 0):
                    setattr(app, k, v)
            app.save()
            updated += 1

    emails_new = 0
    for e in data['email_updates']:
        email, was_created = MuseEmailUpdate.objects.update_or_create(
            user=user, message_id=e['message_id'],
            defaults={
                'run': run, 'kind': e['type'], 'company': e['company'], 'role': e['role'],
                'subject': e['subject'], 'summary': e['summary'], 'deadline': e['deadline'],
                'received_at': e['received_at'],
            },
        )
        emails_new += int(was_created)
        app = (_find_application(user, e['company'], e['role'], e['job_url'])
               if e['job_url'] else None) or _apply_email(user, email, run_date)
        if app and email.application_id != app.id:
            email.application = app
            email.save(update_fields=['application'])
        new_status = EMAIL_TO_STATUS.get(e['type'])
        if app and new_status and STATUS_RANK[new_status] > STATUS_RANK.get(app.status, 0):
            app.status = new_status
            app.save(update_fields=['status'])

    for b in data['blocked']:
        key = job_key(b['company'], b['role'], b['job_url'])
        item = MuseBlockedItem.objects.filter(user=user, key=key).first()
        if item is None:
            MuseBlockedItem.objects.create(
                user=user, key=key, company=b['company'], role=b['role'], job_link=b['job_url'],
                reason=b['reason'], action_needed=b['action_needed'], status=b['status'],
                first_seen=run_date, last_seen=run_date,
                resolved_at=timezone.now() if b['status'] == MuseBlockedItem.Status.RESOLVED else None,
            )
            continue
        item.reason = b['reason'] or item.reason
        item.action_needed = b['action_needed'] or item.action_needed
        if item.last_seen != run_date:
            item.attempts += 1
            item.last_seen = run_date
        if b['status'] != item.status:
            item.status = b['status']
            item.resolved_at = timezone.now() if b['status'] == MuseBlockedItem.Status.RESOLVED else None
        item.save()

    for g in data['skill_gaps']:
        MuseSkillGap.objects.update_or_create(
            user=user, skill=g['skill'].strip(),
            defaults={'mentions': g['mentions'], 'suggestion': g['suggestion'], 'last_seen': run_date},
        )

    if pdfs:
        run.resume_examples.all().delete()
        MuseResumeExample.objects.bulk_create([
            MuseResumeExample(user=user, run=run, company=i['company'], role=i['role'], filename=i['filename'], pdf=pdf)
            for i, pdf in pdfs
        ])

    # Older emails may match applications that arrived in this report.
    relink_unmatched_emails(user)

    return {
        'run_date': run_date.isoformat(),
        'applications_created': created,
        'applications_updated': updated,
        'email_updates_new': emails_new,
        'blocked': len(data['blocked']),
        'skill_gaps': len(data['skill_gaps']),
        'resume_examples': len(pdfs),
    }
