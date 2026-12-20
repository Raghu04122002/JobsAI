"""Save one agent report. Safe to send the same report again: applications are matched, not duplicated."""
from django.db import transaction
from django.utils import timezone

from applications.models import Application
from companies.services import get_or_create_company
from muse.ingest import STATUS_RANK, job_key

from .models import AgentReport
from .serializers import STATUS_IN


@transaction.atomic
def save_agent_report(user, agent_key, data) -> dict:
    agent_name = (data.get('agent') or '').strip() or agent_key.name
    created = updated = 0
    companies = set()

    for a in data['applications']:
        company = get_or_create_company(user, a['company'], a['company_details'])
        if company:
            companies.add(company.id)
        key = job_key(a['company'], a['role'], a['job_url'], a['location'])
        status = STATUS_IN[a['status']]
        fields = {
            'company': a['company'], 'role': a['role'], 'location': a['location'], 'salary': a['salary'],
            'role_type': a['role_type'], 'job_link': a['job_url'], 'confirmation': a['confirmation'],
            'match_score': a['match_score'], 'notes': a['notes'], 'job_description': a['job_description'],
        }
        app, was_created = Application.objects.get_or_create(
            user=user, external_key=key,
            defaults={
                **fields, 'status': status, 'source': Application.Source.AGENT, 'agent_name': agent_name,
                'company_ref': company, 'applied_date': a['applied_date'] or timezone.localdate(),
            },
        )
        if was_created:
            created += 1
            continue
        for k, v in fields.items():
            if v not in ('', 0):
                setattr(app, k, v)
        if company:
            app.company_ref = company
        # Statuses only move forward, so an old report can't undo an interview.
        if STATUS_RANK[status] > STATUS_RANK.get(app.status, 0):
            app.status = status
        app.save()
        updated += 1

    AgentReport.objects.create(
        user=user, agent_key=agent_key, agent_name=agent_name,
        applications_created=created, applications_updated=updated, companies_touched=len(companies),
    )
    return {'agent': agent_name, 'applications_created': created, 'applications_updated': updated,
            'companies': len(companies)}
