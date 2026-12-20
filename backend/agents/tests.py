from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from applications.models import Application
from companies.models import Company

from .models import AgentKey, AgentReport

URL = '/api/v1/agent-reports/'


def report(**overrides):
    data = {
        'agent': 'My GPT agent',
        'applications': [{
            'company': 'Acme Corp',
            'role': 'Backend Engineer',
            'applied_date': '2026-12-19',
            'job_url': 'https://acme.com/jobs/1',
            'location': 'Chicago, IL',
            'job_description': 'Build APIs in Python and Kafka.',
            'company_details': {
                'website': 'https://acme.com', 'industry': 'Robotics', 'size': '201-500',
                'headquarters': 'Chicago, IL', 'description': 'Makes robots.',
            },
        }],
    }
    data.update(overrides)
    return data


class AgentReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='raghu', email='r@example.com', password='pw-123456')
        self.other = User.objects.create_user(username='other', email='o@example.com', password='pw-123456')
        self.key, self.raw = AgentKey.create_for(self.user, 'GPT agent')
        self.client = APIClient()

    def post(self, data, raw=None):
        return self.client.post(URL, data, format='json', HTTP_AUTHORIZATION=f'Bearer {raw or self.raw}')

    def test_rejects_missing_and_bad_keys(self):
        self.assertEqual(self.client.post(URL, report(), format='json').status_code, 401)
        self.assertEqual(self.post(report(), raw='jai_wrong').status_code, 401)
        self.assertEqual(self.post(report(), raw='not-a-key').status_code, 401)

    def test_saves_application_company_and_description(self):
        res = self.post(report())
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()['applications_created'], 1)
        app = Application.objects.get(user=self.user)
        self.assertEqual(app.source, Application.Source.AGENT)
        self.assertEqual(app.agent_name, 'My GPT agent')
        self.assertIn('Kafka', app.job_description)
        self.assertEqual(app.company_ref.industry, 'Robotics')
        self.assertEqual(app.company_ref.website, 'https://acme.com')
        self.assertEqual(AgentReport.objects.get().applications_created, 1)
        self.key.refresh_from_db()
        self.assertIsNotNone(self.key.last_used_at)

    def test_resending_updates_and_status_only_moves_forward(self):
        self.post(report())
        r2 = report()
        r2['applications'][0]['status'] = 'interview'
        self.assertEqual(self.post(r2).json()['applications_updated'], 1)
        r3 = report()
        r3['applications'][0]['status'] = 'applied'
        self.post(r3)
        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(Application.objects.get().status, Application.Status.INTERVIEW)

    def test_revoked_key_stops_working(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(f'/api/agent-keys/{self.key.id}/').status_code, 204)
        self.client.force_authenticate(None)
        self.assertEqual(self.post(report()).status_code, 401)

    def test_key_create_returns_raw_key_once(self):
        self.client.force_authenticate(self.user)
        res = self.client.post('/api/agent-keys/', {'name': 'Claude agent'}, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.json()['key'].startswith('jai_'))
        listing = self.client.get('/api/agent-keys/').json()
        self.assertTrue(all('key' not in k for k in listing))

    def test_company_search_and_detail_are_per_user(self):
        self.post(report())
        Company.objects.create(user=self.other, name='Acme Corp', normalized_name='acme corp')
        self.client.force_authenticate(self.user)
        found = self.client.get('/api/companies/', {'search': 'acme'}).json()
        rows = found['results'] if isinstance(found, dict) else found
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['application_count'], 1)
        detail = self.client.get(f"/api/companies/{rows[0]['id']}/").json()
        self.assertEqual(detail['headquarters'], 'Chicago, IL')
        self.assertIn('Kafka', detail['applications'][0]['job_description'])
        other_id = Company.objects.get(user=self.other).id
        self.assertEqual(self.client.get(f'/api/companies/{other_id}/').status_code, 404)

    def test_application_date_filter_and_daily_stats(self):
        self.post(report())
        r2 = report()
        r2['applications'][0].update({'company': 'Globex', 'job_url': 'https://globex.com/1',
                                      'applied_date': '2026-12-20'})
        self.post(r2)
        self.client.force_authenticate(self.user)
        day = self.client.get('/api/applications/', {'date': '2026-12-20'}).json()
        self.assertEqual([a['company'] for a in day['results']], ['Globex'])
        stats = self.client.get('/api/applications/stats/',
                                {'date_from': '2026-12-18', 'date_to': '2026-12-20'}).json()
        self.assertEqual([d['count'] for d in stats['days']], [0, 1, 1])

    def test_manual_application_gets_linked_to_company(self):
        self.client.force_authenticate(self.user)
        res = self.client.post('/api/applications/', {
            'company': 'Initech', 'role': 'SWE', 'applied_date': '2026-12-20', 'status': 'APPLIED',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        self.assertIsNotNone(res.json()['company_id'] or Application.objects.get().company_ref_id)
