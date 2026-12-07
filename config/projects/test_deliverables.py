from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from clients.models import Client
from payments.models import Payment
from projects.models import Project, ProjectDeliverable


class ProjectDeliverableAPITests(APITestCase):

    def setUp(self):

        self.company = Client.objects.create(
            name='Deliverable Company',
            contact_person='Test Contact',
            email='deliverables@example.com',
            phone='9800000000',
            address='Kathmandu'
        )

        self.client_user = User.objects.create_user(
            username='deliverableclient',
            email='deliverableclient@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.other_client_user = User.objects.create_user(
            username='deliverableclient2',
            email='deliverableclient2@example.com',
            password='TestPassword@123',
            role=User.Role.CLIENT,
            client=self.company
        )

        self.manager = User.objects.create_user(
            username='deliverablemanager',
            email='deliverablemanager@example.com',
            password='TestPassword@123',
            role=User.Role.PROJECT_MANAGER
        )

        self.admin = User.objects.create_user(
            username='deliverableadmin',
            email='deliverableadmin@example.com',
            password='TestPassword@123',
            role=User.Role.ADMIN
        )

        self.project = Project.objects.create(
            name='Deliverable Project',
            client=self.company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
            total_amount=Decimal('1000.00'),
            advance_percentage=Decimal('30.00'),
            status=Project.Status.COMPLETED
        )

        self.url = reverse('project-deliverables-list')

    def upload_file(self):
        return SimpleUploadedFile(
            'handover.pdf',
            b'WorkSphere project handover file',
            content_type='application/pdf'
        )

    def mark_project_fully_paid(self):
        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.FULL,
            amount=Decimal('1000.00'),
            status=Payment.PaymentStatus.PAID
        )

    def test_project_manager_cannot_upload_before_full_payment(self):

        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'title': 'Final Handover',
                'description': 'Final project files',
                'file': self.upload_file()
            },
            format='multipart'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(ProjectDeliverable.objects.count(), 0)


    def test_deliverables_require_project_completion_even_when_paid(self):

        self.mark_project_fully_paid()
        self.project.status = Project.Status.IN_PROGRESS
        self.project.save(update_fields=['status'])

        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'title': 'Premature Handover',
                'file': self.upload_file()
            },
            format='multipart'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(ProjectDeliverable.objects.count(), 0)

    def test_project_manager_can_upload_after_full_payment(self):

        self.mark_project_fully_paid()
        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'title': 'Final Handover',
                'description': 'Final project files',
                'file': self.upload_file()
            },
            format='multipart'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(ProjectDeliverable.objects.count(), 1)
        self.assertEqual(
            ProjectDeliverable.objects.first().uploaded_by,
            self.manager
        )

    def test_client_can_view_deliverables_after_full_payment(self):

        self.mark_project_fully_paid()
        self.client.force_authenticate(user=self.manager)

        create_response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'title': 'Final Handover',
                'file': self.upload_file()
            },
            format='multipart'
        )

        self.assertEqual(
            create_response.status_code,
            status.HTTP_201_CREATED
        )

        self.client.force_authenticate(user=self.client_user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['title'],
            'Final Handover'
        )

    def test_another_user_in_same_company_cannot_view_deliverables(self):

        self.mark_project_fully_paid()
        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        self.client.force_authenticate(user=self.other_client_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

        detail_response = self.client.get(
            reverse(
                'project-deliverables-detail',
                kwargs={'pk': deliverable.id}
            )
        )

        self.assertEqual(
            detail_response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_client_cannot_upload_deliverables(self):

        self.mark_project_fully_paid()
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.url,
            {
                'project': self.project.id,
                'title': 'Client Upload',
                'file': self.upload_file()
            },
            format='multipart'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_employee_cannot_access_deliverables(self):

        employee = User.objects.create_user(
            username='deliverableemployee',
            email='deliverableemployee@example.com',
            password='TestPassword@123',
            role=User.Role.EMPLOYEE
        )

        self.client.force_authenticate(user=employee)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_admin_can_list_deliverables(self):

        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Admin Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            deliverable.id
        )


    def test_client_can_download_own_deliverable_after_full_payment(self):

        self.mark_project_fully_paid()
        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(
            reverse(
                'project-deliverables-download',
                kwargs={'pk': deliverable.id}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Disposition'].split(';')[0], 'attachment')
        self.assertEqual(response['Cache-Control'], 'private, no-store')

    def test_another_client_cannot_download_deliverable(self):

        self.mark_project_fully_paid()
        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        self.client.force_authenticate(user=self.other_client_user)

        response = self.client.get(
            reverse(
                'project-deliverables-download',
                kwargs={'pk': deliverable.id}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_download_deliverable(self):

        self.mark_project_fully_paid()
        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )
        employee = User.objects.create_user(
            username='downloademployee',
            email='downloademployee@example.com',
            password='TestPassword@123',
            role=User.Role.EMPLOYEE
        )

        self.client.force_authenticate(user=employee)

        response = self.client.get(
            reverse(
                'project-deliverables-download',
                kwargs={'pk': deliverable.id}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_user_cannot_download_deliverable(self):

        self.mark_project_fully_paid()
        deliverable = ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        response = self.client.get(
            reverse(
                'project-deliverables-download',
                kwargs={'pk': deliverable.id}
            )
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deliverable_api_does_not_expose_direct_file_url(self):

        self.mark_project_fully_paid()
        ProjectDeliverable.objects.create(
            project=self.project,
            title='Private Handover',
            file=self.upload_file(),
            uploaded_by=self.manager
        )

        self.client.force_authenticate(user=self.client_user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result = response.data['results'][0]
        self.assertNotIn('file', result)
        self.assertIn('/api/projects/deliverables/', result['download_url'])
