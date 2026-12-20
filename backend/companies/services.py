"""Find or create the Company for an application, and merge in details agents send."""
import re

from .models import Company

DETAIL_FIELDS = (
    'website', 'careers_url', 'linkedin_url', 'logo_url', 'industry', 'size', 'headquarters', 'founded', 'description',
)


def normalize_name(name: str) -> str:
    name = re.sub(r'\s+', ' ', (name or '').strip().lower())
    return name.rstrip('.,')[:255]


def get_or_create_company(user, name: str, details: dict | None = None) -> Company | None:
    """Return the user's Company for `name`, creating it if needed.

    Non-empty values in `details` overwrite what's stored, so the newest report wins.
    """
    key = normalize_name(name)
    if not key:
        return None
    company, _ = Company.objects.get_or_create(user=user, normalized_name=key, defaults={'name': name.strip()[:255]})
    if details:
        changed = []
        for field in DETAIL_FIELDS:
            value = details.get(field)
            if value and getattr(company, field) != value:
                setattr(company, field, value)
                changed.append(field)
        if changed:
            company.save(update_fields=changed + ['updated_at'])
    return company


def attach_company(application, details: dict | None = None):
    """Link an application to its Company (by name). Saves only if the link changed."""
    company = get_or_create_company(application.user, application.company, details)
    if company and application.company_ref_id != company.id:
        application.company_ref = company
        application.save(update_fields=['company_ref'])
    return company
