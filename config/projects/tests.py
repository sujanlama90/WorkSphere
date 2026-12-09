from decimal import Decimal
from datetime import date, timedelta
from unittest.mock import patch

from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from clients.models import Client
from .models import Project, ProjectRequest
from payments.models import Payment
from notifications.models import Notification
from audit_logs.models import AuditLog


class ProjectAPITestCase(APITestCase):

    def setUp(self):
        self.password = "WorkSphere@2026Strong"

        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

        self.manager = User.objects.create_user(
            username="manager",
            email="manager@example.com",
            password=self.password,
            role=User.Role.PROJECT_MANAGER,
        )

        self.manager2 = User.objects.create_user(
            username="manager2",
            email="manager2@example.com",
            password=self.password,
            role=User.Role.PROJECT_MANAGER,
        )

        self.employee = User.objects.create_user(
            username="employee",
            email="employee@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

        self.employee2 = User.objects.create_user(
            username="employee2",
            email="employee2@example.com",
            password=self.password,
            role=User.Role.EMPLOYEE,
        )

        self.client_company = Client.objects.create(
            name="ABC Technologies",
            contact_person="Ram Sharma",
            email="ram@abc.com",
            phone="9800000000",
            address="Kathmandu, Nepal",
        )

        self.client_user = User.objects.create_user(
            username="clientuser",
            email="clientuser@example.com",
            password=self.password,
            role=User.Role.CLIENT,
            client=self.client_company,
        )

        self.other_company = Client.objects.create(
            name="XYZ Technologies",
            contact_person="Hari Sharma",
            email="hari@xyz.com",
            phone="9811111111",
            address="Pokhara, Nepal",
        )

        self.other_client_user = User.objects.create_user(
            username="otherclient",
            email="otherclient@example.com",
            password=self.password,
            role=User.Role.CLIENT,
            client=self.other_company,
        )

        self.project = Project.objects.create(
            name="WorkSphere Development",
            description="Develop WorkSphere backend",
            client=self.client_company,
            client_user=self.client_user,
            project_manager=self.manager,
            start_date=date.today(),
            deadline=date.today() + timedelta(days=30),
        )

        self.project.employees.add(self.employee)

        self.url = reverse('projects-list')

    def project_data(self, **overrides):
        data = {
            "name": "New Project",
            "description": "New project description",
            "client": self.client_company.id,
            "client_user": self.client_user.id,
            "project_manager": self.manager.id,
            "employees": [self.employee.id],
            "start_date": str(date.today()),
            "deadline": str(date.today() + timedelta(days=30)),
            "priority": Project.Priority.HIGH,
        }

        data.update(overrides)
        return data

    # --------------------------------------------------
    # CREATE TESTS
    # --------------------------------------------------

    def test_admin_can_create_project(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            Project.objects.filter(name="New Project").exists()
        )

    def test_admin_cannot_create_project_without_client_user(self):
        self.client.force_authenticate(user=self.admin)

        data = self.project_data()
        data.pop("client_user")

        response = self.client.post(
            self.url,
            data,
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("client_user", response.data)

    def test_manager_cannot_create_project(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            self.project_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_manager_cannot_create_project_with_another_manager(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            self.url,
            self.project_data(
                project_manager=self.manager2.id
            ),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_employee_cannot_create_project(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.post(
            self.url,
            self.project_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # --------------------------------------------------
    # READ AND ROLE-BASED QUERYSET TESTS
    # --------------------------------------------------

    def test_admin_can_view_all_projects(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    def test_manager_can_view_own_projects(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    def test_employee_can_view_assigned_projects(self):
        self.client.force_authenticate(user=self.employee)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    def test_client_can_view_own_projects(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    def test_client_cannot_view_other_company_projects(self):
        self.client.force_authenticate(user=self.other_client_user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 0)

    # --------------------------------------------------
    # UPDATE AND DELETE TESTS
    # --------------------------------------------------

    def test_admin_can_update_project(self):
        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"name": "Updated Project"},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.name,
            "Updated Project"
        )

    def test_manager_cannot_change_project_client(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {
                "client": self.other_company.id
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.client,
            self.client_company
        )

    def test_manager_can_update_own_project_details(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {
                "name": "Updated By Project Manager",
                "description": "Updated project description",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.name,
            "Updated By Project Manager"
        )

        self.assertEqual(
            self.project.description,
            "Updated project description"
        )

    def test_admin_cannot_complete_project_without_verified_payment(self):
        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"status": Project.Status.COMPLETED},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("verified Advance or Full Payment", str(response.data["status"]))

        self.project.refresh_from_db()
        self.assertNotEqual(self.project.status, Project.Status.COMPLETED)

    def test_manager_cannot_complete_project_without_verified_payment(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"status": Project.Status.COMPLETED},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.project.refresh_from_db()
        self.assertNotEqual(self.project.status, Project.Status.COMPLETED)

    def test_admin_can_complete_project_after_verified_advance_payment(self):
        self.project.total_amount = Decimal("1000.00")
        self.project.save(update_fields=["total_amount"])

        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("300.00"),
            status=Payment.PaymentStatus.PAID,
            transaction_code="VERIFIED-ADVANCE",
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"status": Project.Status.COMPLETED},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.COMPLETED)

    def test_admin_can_complete_project_after_verified_full_payment(self):
        self.project.total_amount = Decimal("1000.00")
        self.project.save(update_fields=["total_amount"])

        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.FULL,
            amount=Decimal("1000.00"),
            status=Payment.PaymentStatus.PAID,
            transaction_code="VERIFIED-FULL",
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"status": Project.Status.COMPLETED},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.COMPLETED)

    def test_employee_cannot_update_project(self):
        self.client.force_authenticate(user=self.employee)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"name": "Updated Project"},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_employee_cannot_delete_project(self):
        self.client.force_authenticate(user=self.employee)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_project_manager_cannot_delete_project(self):
        self.client.force_authenticate(user=self.manager)
        url = reverse('projects-detail', kwargs={'pk': self.project.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_admin_can_permanently_delete_project_without_payment_records(self):
        self.client.force_authenticate(user=self.admin)
        project_id = self.project.id
        url = reverse('projects-detail', kwargs={'pk': project_id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Project.objects.filter(pk=project_id).exists())

    def test_admin_cannot_permanently_delete_project_with_any_payment_record(self):
        payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.ADVANCE,
            amount=Decimal("300.00"),
            status=Payment.PaymentStatus.PENDING,
        )
        self.client.force_authenticate(user=self.admin)
        url = reverse('projects-detail', kwargs={'pk': self.project.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Archive the project instead", str(response.data))
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())

    def test_admin_can_archive_project_with_payment_records_and_keep_history(self):
        payment = Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.FULL,
            amount=Decimal("1000.00"),
            status=Payment.PaymentStatus.PAID,
        )
        self.client.force_authenticate(user=self.admin)
        url = reverse('projects-archive', kwargs={'pk': self.project.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_archived)
        self.assertIsNotNone(self.project.archived_at)
        self.assertEqual(self.project.archived_by, self.admin)
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())

    def test_admin_cannot_archive_project_without_payment_records(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse('projects-archive', kwargs={'pk': self.project.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.project.refresh_from_db()
        self.assertFalse(self.project.is_archived)

    def test_archived_projects_are_hidden_from_all_active_project_lists(self):
        Payment.objects.create(
            project=self.project,
            client=self.client_user,
            payment_type=Payment.PaymentType.FULL,
            amount=Decimal("1000.00"),
            status=Payment.PaymentStatus.PAID,
        )
        self.project.is_archived = True
        self.project.archived_by = self.admin
        self.project.save(update_fields=["is_archived", "archived_by"])

        for user in [self.admin, self.manager, self.employee, self.client_user]:
            self.client.force_authenticate(user=user)
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data['count'], 0)

        self.client.force_authenticate(user=self.admin)
        archived_url = reverse('projects-archived')
        archived_response = self.client.get(archived_url)
        self.assertEqual(archived_response.status_code, status.HTTP_200_OK)
        self.assertEqual(archived_response.data['count'], 1)

    def test_admin_can_restore_archived_project(self):
        self.project.is_archived = True
        self.project.archived_by = self.admin
        self.project.save(update_fields=["is_archived", "archived_by"])
        self.client.force_authenticate(user=self.admin)
        url = reverse('projects-restore', kwargs={'pk': self.project.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.project.refresh_from_db()
        self.assertFalse(self.project.is_archived)
        self.assertIsNone(self.project.archived_at)
        self.assertIsNone(self.project.archived_by)

    def test_project_manager_cannot_archive_or_restore_projects(self):
        self.project.is_archived = True
        self.project.save(update_fields=["is_archived"])
        self.client.force_authenticate(user=self.manager)
        archive_url = reverse('projects-archive', kwargs={'pk': self.project.id})
        restore_url = reverse('projects-restore', kwargs={'pk': self.project.id})
        self.assertEqual(self.client.post(archive_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(restore_url).status_code, status.HTTP_403_FORBIDDEN)

    # --------------------------------------------------
    # VALIDATION TESTS
    # --------------------------------------------------

    def test_deadline_cannot_be_before_start_date(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(
                deadline=str(date.today() - timedelta(days=1))
            ),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_inactive_client_cannot_be_assigned(self):
        inactive_company = Client.objects.create(
            name="Inactive Company",
            contact_person="Test Person",
            email="inactive@example.com",
            phone="9822222222",
            address="Kathmandu",
            is_active=False,
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(
                client=inactive_company.id
            ),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_non_employee_cannot_be_assigned_as_employee(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(
                employees=[self.manager.id]
            ),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # --------------------------------------------------
    # NOTIFICATION TESTS
    # --------------------------------------------------

    def test_project_creation_sends_notifications(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.manager,
                title="New Project Assigned",
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.employee,
                title="New Project Assigned",
            ).exists()
        )

    def test_manager_assigning_new_employee_sends_notification_and_email(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        with patch(
            'projects.views.send_work_sphere_email'
        ) as mock_email:

            with self.captureOnCommitCallbacks(execute=True):

                response = self.client.patch(
                    url,
                    {
                        "employees": [
                            self.employee.id,
                            self.employee2.id,
                        ]
                    },
                    format='json'
                )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.employee2,
                title="New Project Assigned",
            ).exists()
        )

        mock_email.assert_called_once()

    def test_existing_employee_does_not_receive_duplicate_notification(self):
        self.client.force_authenticate(user=self.manager)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        with patch(
            'projects.views.send_work_sphere_email'
        ) as mock_email:

            with self.captureOnCommitCallbacks(execute=True):

                response = self.client.patch(
                    url,
                    {
                        "employees": [
                            self.employee.id,
                        ]
                    },
                    format='json'
                )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        self.assertEqual(
            Notification.objects.filter(
                recipient=self.employee,
                title="New Project Assigned",
            ).count(),
            0
        )

        mock_email.assert_not_called()

    # --------------------------------------------------
    # AUDIT LOG TESTS
    # --------------------------------------------------

    def test_project_creation_creates_audit_log(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            self.url,
            self.project_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        project = Project.objects.get(name="New Project")

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='CREATE',
                model_name='Project',
                object_id=str(project.id)
            ).exists()
        )

    def test_project_update_creates_audit_log(self):
        self.client.force_authenticate(user=self.admin)

        url = reverse(
            'projects-detail',
            kwargs={'pk': self.project.id}
        )

        response = self.client.patch(
            url,
            {"name": "Updated Project"},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='UPDATE',
                model_name='Project',
                object_id=str(self.project.id)
            ).exists()
        )

    def test_project_delete_creates_audit_log(self):
        self.client.force_authenticate(user=self.admin)

        project_id = self.project.id

        url = reverse(
            'projects-detail',
            kwargs={'pk': project_id}
        )

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )

        self.assertFalse(
            Project.objects.filter(id=project_id).exists()
        )

        self.assertTrue(
            AuditLog.objects.filter(
                user=self.admin,
                action='DELETE',
                model_name='Project',
                object_id=str(project_id)
            ).exists()
        )


# ======================================================
# PROJECT REQUEST API TESTS
# ======================================================

class ProjectRequestAPITestCase(APITestCase):

    def setUp(self):
        self.password = "WorkSphere@2026Strong"

        self.admin = User.objects.create_user(
            username="requestadmin",
            email="requestadmin@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

        self.manager = User.objects.create_user(
            username="requestmanager",
            email="requestmanager@example.com",
            password=self.password,
            role=User.Role.PROJECT_MANAGER,
        )

        self.client_company = Client.objects.create(
            name="Request ABC Technologies",
            contact_person="Ram Sharma",
            email="requestabc@example.com",
            phone="9800000000",
            address="Kathmandu, Nepal",
        )

        self.client_user = User.objects.create_user(
            username="requestclient",
            email="requestclient@example.com",
            password=self.password,
            role=User.Role.CLIENT,
            client=self.client_company,
        )

        self.other_company = Client.objects.create(
            name="Request XYZ Technologies",
            contact_person="Hari Sharma",
            email="requestxyz@example.com",
            phone="9811111111",
            address="Pokhara, Nepal",
        )

        self.other_client_user = User.objects.create_user(
            username="requestotherclient",
            email="requestotherclient@example.com",
            password=self.password,
            role=User.Role.CLIENT,
            client=self.other_company,
        )

        self.unassigned_client = User.objects.create_user(
            username="unassignedclient",
            email="unassigned@example.com",
            password=self.password,
            role=User.Role.CLIENT,
        )

        self.list_url = reverse('project-requests-list')

    def project_request_data(self, **overrides):
        data = {
            "name": "E-commerce Website",
            "description": "Build an online shopping website.",
            "project_type": "WEB",
            "requirements": "Payment gateway and user authentication.",
            "expected_start_date": str(date.today()),
            "expected_deadline": str(date.today() + timedelta(days=60)),
        }

        data.update(overrides)
        return data

    def create_project_request(self, user=None):
        self.client.force_authenticate(
            user=user or self.client_user
        )

        response = self.client.post(
            self.list_url,
            self.project_request_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data
        )

        return ProjectRequest.objects.get(id=response.data['id'])

    # --------------------------------------------------
    # CREATE TESTS
    # --------------------------------------------------

    def test_client_can_submit_project_request(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.list_url,
            self.project_request_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data
        )

        project_request = ProjectRequest.objects.get(
            id=response.data['id']
        )

        self.assertEqual(
            project_request.client,
            self.client_company
        )

        self.assertEqual(
            project_request.requested_by,
            self.client_user
        )

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )

    def test_client_cannot_submit_project_request_with_past_expected_start_date(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.list_url,
            self.project_request_data(
                expected_start_date=str(date.today() - timedelta(days=1))
            ),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertIn('expected_start_date', response.data)
        self.assertEqual(ProjectRequest.objects.count(), 0)

    def test_unassigned_client_cannot_submit_project_request(self):
        self.client.force_authenticate(
            user=self.unassigned_client
        )

        response = self.client.post(
            self.list_url,
            self.project_request_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            ProjectRequest.objects.count(),
            0
        )

    def test_inactive_company_client_cannot_submit_request(self):
        self.client_company.is_active = False
        self.client_company.save()

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            self.list_url,
            self.project_request_data(),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # --------------------------------------------------
    # READ AND DATA ISOLATION TESTS
    # --------------------------------------------------

    def test_client_can_view_own_project_requests(self):
        self.create_project_request()

        self.client.force_authenticate(user=self.client_user)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    def test_client_cannot_view_other_users_project_requests(self):
        project_request = self.create_project_request()

        self.client.force_authenticate(
            user=self.other_client_user
        )

        response = self.client.get(
            self.list_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 0)

        detail_url = reverse(
            'project-requests-detail',
            kwargs={'pk': project_request.id}
        )

        detail_response = self.client.get(detail_url)

        self.assertEqual(
            detail_response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_admin_can_view_all_project_requests(self):
        self.create_project_request()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(response.data['count'], 1)

    # --------------------------------------------------
    # ADMIN REVIEW TESTS
    # --------------------------------------------------

    def test_admin_can_approve_project_request(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "admin_feedback": "Your project request is approved.",
                "project_manager": self.manager.id,
                "total_amount": "100000.00",
                "advance_percentage": "40.00",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.APPROVED
        )

        self.assertIsNotNone(project_request.project)

        self.assertEqual(
            project_request.project.client,
            self.client_company
        )

        self.assertEqual(
            project_request.project.client_user,
            self.client_user
        )

        self.assertEqual(
            project_request.project.project_manager,
            self.manager
        )

        self.assertEqual(
            project_request.project.total_amount,
            Decimal("100000.00")
        )

        self.assertEqual(
            project_request.project.advance_percentage,
            Decimal("40.00")
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Project Request Approved"
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.manager,
                title="New Project Assigned"
            ).exists()
        )

    def test_admin_cannot_approve_without_project_manager(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "admin_feedback": "Approved.",
                "total_amount": "100000.00",
                "advance_percentage": "40.00",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )

        self.assertIsNone(project_request.project)

    def test_admin_cannot_assign_invalid_project_manager(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "project_manager": 99999,
                "total_amount": "100000.00",
                "advance_percentage": "40.00",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )

    def test_admin_cannot_approve_without_project_pricing(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "project_manager": self.manager.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertIn("total_amount", response.data)
        self.assertIn("advance_percentage", response.data)

        project_request.refresh_from_db()
        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )
        self.assertIsNone(project_request.project)

    def test_admin_cannot_approve_with_zero_project_amount(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "project_manager": self.manager.id,
                "total_amount": "0.00",
                "advance_percentage": "40.00",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        project_request.refresh_from_db()
        self.assertIsNone(project_request.project)

    def test_admin_cannot_set_advance_percentage_to_100(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "project_manager": self.manager.id,
                "total_amount": "100000.00",
                "advance_percentage": "100.00",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        project_request.refresh_from_db()
        self.assertIsNone(project_request.project)

    def test_admin_can_reject_project_request(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.REJECTED,
                "admin_feedback": "The proposed requirements need revision.",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.REJECTED
        )

        self.assertIsNone(project_request.project)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Project Request Rejected"
            ).exists()
        )

        self.assertEqual(Project.objects.count(), 0)

    def test_admin_can_request_more_information(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.NEEDS_INFORMATION,
                "admin_feedback": "Please provide more details.",
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.NEEDS_INFORMATION
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="More Information Required"
            ).exists()
        )

    def test_admin_cannot_reject_without_feedback(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.REJECTED,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_admin_cannot_review_without_status(self):
        project_request = self.create_project_request()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "admin_feedback": "Some feedback."
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )

        self.assertIsNone(project_request.project)

    def test_reviewed_request_cannot_be_reviewed_again(self):
        project_request = self.create_project_request()

        project_request.status = ProjectRequest.Status.REJECTED
        project_request.save()

        review_url = reverse(
            'project-requests-review',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            review_url,
            {
                "status": ProjectRequest.Status.APPROVED,
                "project_manager": self.manager.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    # --------------------------------------------------
    # CLIENT RESUBMIT TESTS
    # --------------------------------------------------

    def test_client_can_resubmit_additional_information(self):
        project_request = self.create_project_request()

        project_request.status = ProjectRequest.Status.NEEDS_INFORMATION
        project_request.admin_feedback = "Please provide more details."
        project_request.reviewed_by = self.admin
        project_request.save()

        resubmit_url = reverse(
            'project-requests-resubmit',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            resubmit_url,
            {
                "additional_information": "We need customer login and payment integration."
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        project_request.refresh_from_db()

        self.assertEqual(
            project_request.status,
            ProjectRequest.Status.PENDING
        )

        self.assertEqual(
            project_request.admin_feedback,
            ""
        )

        self.assertIsNone(project_request.reviewed_by)

        self.assertIn(
            "We need customer login and payment integration.",
            project_request.requirements
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin,
                title="Project Request Updated"
            ).exists()
        )

    def test_client_cannot_resubmit_without_additional_information(self):
        project_request = self.create_project_request()

        project_request.status = ProjectRequest.Status.NEEDS_INFORMATION
        project_request.save()

        resubmit_url = reverse(
            'project-requests-resubmit',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            resubmit_url,
            {},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_client_cannot_resubmit_request_in_wrong_status(self):
        project_request = self.create_project_request()

        resubmit_url = reverse(
            'project-requests-resubmit',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            resubmit_url,
            {
                "additional_information": "Some additional details."
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_client_cannot_resubmit_another_users_request(self):
        project_request = self.create_project_request()

        project_request.status = ProjectRequest.Status.NEEDS_INFORMATION
        project_request.save()

        resubmit_url = reverse(
            'project-requests-resubmit',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(
            user=self.other_client_user
        )

        response = self.client.post(
            resubmit_url,
            {
                "additional_information": "Trying to access another request."
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_client_can_cancel_pending_project_request(self):
        project_request = self.create_project_request()
        cancel_url = reverse(
            'project-requests-cancel',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        project_request.refresh_from_db()
        self.assertEqual(project_request.status, ProjectRequest.Status.CANCELLED)
        self.assertTrue(Notification.objects.filter(
            recipient=self.admin,
            title="Project Request Cancelled"
        ).exists())
        self.assertTrue(Notification.objects.filter(
            recipient=self.client_user,
            title="Project Request Cancelled"
        ).exists())
        self.assertTrue(AuditLog.objects.filter(
            user=self.client_user,
            model_name='ProjectRequest',
            object_id=str(project_request.id),
            action='UPDATE'
        ).exists())

    def test_client_can_cancel_request_needing_information(self):
        project_request = self.create_project_request()
        project_request.status = ProjectRequest.Status.NEEDS_INFORMATION
        project_request.save(update_fields=["status"])
        cancel_url = reverse(
            'project-requests-cancel',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        project_request.refresh_from_db()
        self.assertEqual(project_request.status, ProjectRequest.Status.CANCELLED)

    def test_client_cannot_cancel_approved_project_request(self):
        project_request = self.create_project_request()
        project_request.status = ProjectRequest.Status.APPROVED
        project_request.save(update_fields=["status"])
        cancel_url = reverse(
            'project-requests-cancel',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        project_request.refresh_from_db()
        self.assertEqual(project_request.status, ProjectRequest.Status.APPROVED)

    def test_client_cannot_cancel_another_users_request(self):
        project_request = self.create_project_request()
        cancel_url = reverse(
            'project-requests-cancel',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.other_client_user)
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        project_request.refresh_from_db()
        self.assertEqual(project_request.status, ProjectRequest.Status.PENDING)

    def test_admin_cannot_cancel_client_project_request(self):
        project_request = self.create_project_request()
        cancel_url = reverse(
            'project-requests-cancel',
            kwargs={'pk': project_request.id}
        )

        self.client.force_authenticate(user=self.admin)
        response = self.client.post(cancel_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        project_request.refresh_from_db()
        self.assertEqual(project_request.status, ProjectRequest.Status.PENDING)

