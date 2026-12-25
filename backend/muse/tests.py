import base64

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from applications.models import Application

from .models import MuseBlockedItem, MuseEmailUpdate, MuseRun

TOKEN = 'test-token-123'
PDF = base64.b64encode(b'%PDF-1.4 fake resume').decode()


def report(**overrides):
    data = {
        'run_date': '2026-12-18',
        'summary': {'applied_today': 2, 'total_submitted': 472, 'total_rejected': 40, 'open_assessments': 1},
        'applications': [
            {'company': 'Acme', 'role': 'Backend Engineer', 'location': 'Chicago, IL', 'salary': '$95k',
             'role_type': 'software', 'job_url': 'https://acme.com/jobs/1', 'confirmation': 'Received'},
            {'company': 'Globex', 'role': 'Data Analyst', 'location': 'Remote', 'role_type': 'analyst'},
        ],
        'email_updates': [
            {'message_id': 'gm-1', 'type': 'assessment', 'company': 'Acme', 'role': 'Backend Engineer',
             'subject': 'HackerRank invite', 'deadline': '2026-12-21T23:59:00Z'},
        ],
        'blocked': [
            {'company': 'Initech', 'role': 'Cloud Engineer', 'job_url': 'https://initech.com/j/9',
             'reason': 'Workday needs email verification', 'action_needed': 'Click the verify link in Gmail'},
        ],
        'skipped': [{'reason': 'No sponsorship', 'count': 12, 'examples': ['Foo - SWE']}],
        'skill_gaps': [{'skill': 'Kubernetes', 'mentions': 18, 'suggestion': 'CKAD + deploy a project on k8s'}],
        'resume_examples': [{'company': 'Acme', 'role': 'Backend Engineer', 'filename': 'acme.pdf', 'pdf_base64': PDF}],
    }
    data.update(overrides)
    return data


@override_settings(MUSE_INGEST_TOKEN=TOKEN, MUSE_USER_EMAIL='raghu@example.com')
class MuseIngestTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='raghu', email='raghu@example.com', password='pw')
        self.muse = APIClient()
        self.muse.credentials(HTTP_X_MUSE_TOKEN=TOKEN)
        self.me = APIClient()
        self.me.force_authenticate(self.user)

    def test_rejects_missing_or_wrong_token(self):
        self.assertEqual(APIClient().post('/api/muse/report/', report(), format='json').status_code, 401)
        bad = APIClient()
        bad.credentials(HTTP_X_MUSE_TOKEN='nope')
        self.assertEqual(bad.post('/api/muse/report/', report(), format='json').status_code, 401)
        self.assertFalse(MuseRun.objects.exists())

    def test_ingest_saves_everything_and_is_idempotent(self):
        r = self.muse.post('/api/muse/report/', report(), format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['applications_created'], 2)

        r = self.muse.post('/api/muse/report/', report(), format='json')
        self.assertEqual(r.data['applications_created'], 0)
        self.assertEqual(Application.objects.filter(user=self.user).count(), 2)
        self.assertEqual(MuseRun.objects.count(), 1)
        self.assertEqual(MuseEmailUpdate.objects.count(), 1)

        acme = Application.objects.get(company='Acme')
        self.assertEqual(acme.source, 'MUSE')
        self.assertEqual(acme.status, 'ASSESSMENT')  # moved by the assessment email

    def test_email_never_moves_status_backwards(self):
        self.muse.post('/api/muse/report/', report(), format='json')
        Application.objects.filter(company='Acme').update(status='INTERVIEW')
        self.muse.post('/api/muse/report/', report(email_updates=[
            {'message_id': 'gm-2', 'type': 'assessment', 'company': 'Acme', 'role': 'Backend Engineer'}]), format='json')
        self.assertEqual(Application.objects.get(company='Acme').status, 'INTERVIEW')

    def test_blocked_attempts_count_across_days(self):
        self.muse.post('/api/muse/report/', report(), format='json')
        self.muse.post('/api/muse/report/', report(run_date='2026-12-19', applications=[]), format='json')
        item = MuseBlockedItem.objects.get()
        self.assertEqual(item.attempts, 2)

        r = self.me.patch(f'/api/muse/blocked/{item.id}/', {'status': 'resolved'}, format='json')
        self.assertEqual(r.status_code, 200)
        detail = self.me.get('/api/muse/runs/latest/').data
        self.assertEqual(detail['blocked'], [])

    def test_dashboard_detail_and_pdf(self):
        self.muse.post('/api/muse/report/', report(), format='json')
        d = self.me.get('/api/muse/runs/latest/').data
        self.assertEqual(d['run']['applied_today'], 2)
        self.assertEqual(len(d['applications']), 2)
        self.assertEqual(d['skill_gaps'][0]['skill'], 'Kubernetes')
        self.assertEqual(d['skipped'][0]['count'], 12)
        pdf = self.me.get(f"/api/muse/resume-examples/{d['resume_examples'][0]['id']}/pdf/")
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF'))

    def test_bad_pdf_rejects_whole_report(self):
        r = self.muse.post('/api/muse/report/', report(resume_examples=[
            {'filename': 'x.pdf', 'pdf_base64': base64.b64encode(b'not a pdf').decode()}]), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(MuseRun.objects.exists())

    def test_other_users_cannot_read(self):
        self.muse.post('/api/muse/report/', report(), format='json')
        other = get_user_model().objects.create_user(username='x', email='x@example.com', password='pw')
        c = APIClient()
        c.force_authenticate(other)
        self.assertEqual(c.get('/api/muse/runs/latest/').data, {'run': None})
        self.assertEqual(APIClient().get('/api/muse/runs/latest/').status_code, 401)

    def test_application_stats_counts_past_first_page(self):
        apps = [{'company': f'Co{i}', 'role': 'SWE'} for i in range(30)]
        self.muse.post('/api/muse/report/', report(applications=apps, email_updates=[]), format='json')
        s = self.me.get('/api/applications/stats/?week_start=2026-12-14').data
        self.assertEqual(s['total'], 30)
        self.assertEqual(s['week_daily'][4], 30)  # Friday Dec 18


@override_settings(MUSE_INGEST_TOKEN=TOKEN, MUSE_USER_EMAIL='raghu@example.com')
class MuseEmailMatchingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='raghu', email='raghu@example.com', password='pw')
        self.muse = APIClient()
        self.muse.credentials(HTTP_X_MUSE_TOKEN=TOKEN)

    def send(self, emails, apps=()):
        r = self.muse.post('/api/muse/report/', report(applications=list(apps), email_updates=emails,
                                                       resume_examples=[]), format='json')
        self.assertEqual(r.status_code, 200, r.data)

    def test_interview_for_unreported_application_creates_it(self):
        self.send([{'message_id': 'i-1', 'type': 'interview', 'company': 'CBRE',
                    'role': 'Data Center Technician', 'subject': 'CBRE SCREENING REQUEST',
                    'received_at': '2026-12-24T15:00:00Z'}])
        app = Application.objects.get(user=self.user, company='CBRE')
        self.assertEqual(app.status, 'INTERVIEW')
        self.assertIsNotNone(app.company_ref)
        self.assertEqual(MuseEmailUpdate.objects.get(message_id='i-1').application, app)

    def test_second_email_without_role_reuses_the_same_application(self):
        self.send([
            {'message_id': 'i-1', 'type': 'interview', 'company': '4SiGHT Supply Chain Group', 'role': 'Solutions Analyst'},
            {'message_id': 'i-2', 'type': 'interview', 'company': '4SIGHT Supply Chain Group', 'role': ''},
        ])
        self.assertEqual(Application.objects.filter(user=self.user).count(), 1)

    def test_matches_despite_case_punctuation_and_suffix(self):
        self.send([{'message_id': 'i-1', 'type': 'interview', 'company': 'Honey Homes, Inc.',
                    'role': 'Talent Strategy   Operations Associate'}],
                  apps=[{'company': 'Honey Homes', 'role': 'Talent Strategy & Operations Associate'}])
        self.assertEqual(Application.objects.filter(user=self.user).count(), 1)
        self.assertEqual(Application.objects.get().status, 'INTERVIEW')

    def test_recruiter_reply_alone_does_not_create_application(self):
        self.send([{'message_id': 'r-1', 'type': 'recruiter_reply', 'company': 'Box', 'role': 'Consultant'}])
        self.assertFalse(Application.objects.exists())

    def test_relink_fixes_old_unmatched_emails(self):
        from .ingest import relink_unmatched_emails
        MuseEmailUpdate.objects.create(user=self.user, message_id='old', kind='rejection', company='Initech', role='SWE')
        self.assertEqual(relink_unmatched_emails(self.user), 1)
        self.assertEqual(Application.objects.get(company='Initech').status, 'REJECTED')
        self.assertEqual(relink_unmatched_emails(self.user), 0)

    def test_application_list_includes_email_updates(self):
        self.send([{'message_id': 'i-1', 'type': 'interview', 'company': 'CBRE', 'role': 'Tech',
                    'subject': 'Screening call', 'received_at': '2026-12-24T15:00:00Z'}])
        me = APIClient()
        me.force_authenticate(self.user)
        row = me.get('/api/applications/').json()['results'][0]
        self.assertEqual(row['updates'][0]['subject'], 'Screening call')
